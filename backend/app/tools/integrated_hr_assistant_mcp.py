
import asyncio
import json
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI
#import ClientSession from mcp.client.session
from mcp.client.session import ClientSession
from app.observability.logger import log_event
import httpx

from app.security.identity import create_identity_token


from mcp.client.streamable_http import streamable_http_client

import time
import uuid
from opentelemetry import trace

import os

MCP_URL = os.getenv(
    "MCP_URL",
    "http://127.0.0.1:8001/mcp"
)

tracer = trace.get_tracer("hr-policy-assistant")

load_dotenv()
client = AsyncOpenAI()

# USD per 1 million tokens.
# Example rates only; configure for your actual model pricing.
INPUT_PRICE_PER_MILLION = float(
    os.getenv("LLM_INPUT_PRICE_PER_MILLION", "0.15")
)
OUTPUT_PRICE_PER_MILLION = float(
    os.getenv("LLM_OUTPUT_PRICE_PER_MILLION", "0.60")
)

SYSTEM_PROMPT = (
    "For leave requests involving a specific number of days "
"and a proposed date, search the HR policy specifically "
"for advance notice requirements, scheduling restrictions, "
"and manager approval rules. "
"Do not conclude that a leave request can proceed merely "
"because the employee has sufficient PTO balance. "
"If the requested notice period conflicts with the policy, "
"explicitly explain that conflict using retrieved evidence. "
)


def calculate_llm_cost(input_tokens, output_tokens):
    return (
        input_tokens * INPUT_PRICE_PER_MILLION
        + output_tokens * OUTPUT_PRICE_PER_MILLION
    ) / 1_000_000

def convert_mcp_tools(mcp_tools):
    """Convert MCP tool definitions to OpenAI tool definitions."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.inputSchema,
            }
        }
        for tool in mcp_tools
    ]


def extract_tool_result(result):
    """Handle structured and text-based MCP responses."""
    if result.isError:
        return json.dumps({
            "error": "MCP tool execution failed",
            "details": [
                block.text
                for block in result.content
                if block.type == "text"
            ]
        })

    if result.structuredContent is not None:
        return json.dumps(result.structuredContent)

    return json.dumps([
        block.text
        for block in result.content
        if block.type == "text"
    ])




async def ask_assistant_mcp(question: str, authenticated_employee_id: str):
    with tracer.start_as_current_span(
        "hr_assistant.process"
    ) as span:
        span.set_attribute("assistant.transport", "mcp-http")
        span.set_attribute("assistant.model", "gpt-4o")

        return await ask_assistant_mcp_impl(question, authenticated_employee_id)

async def ask_assistant_mcp_impl(question: str, authenticated_employee_id: str):

    request_id = str(uuid.uuid4())[:8]
    current_span = trace.get_current_span()
    span_context = current_span.get_span_context()

    trace_id = format(span_context.trace_id, "032x")
    request_start = time.perf_counter()

    total_input_tokens = 0
    total_output_tokens = 0

    log_event(request_id, "request_started")
    log_event(
        request_id,
        "request_started",
        trace_id=trace_id
    )

    token = create_identity_token(authenticated_employee_id)

    http_client = httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    )

    async with http_client:
        async with streamable_http_client(
            MCP_URL,
            http_client=http_client,
        ) as (read, write, _):
            async with ClientSession(read, write) as session:

                await session.initialize()

                # Discover MCP tools dynamically
                discovered = await session.list_tools()
                openai_tools = convert_mcp_tools(discovered.tools)

                #log_event(request_id, "mcp_tools_discovered", tools=[tool.name for tool in discovered.tools])

                messages = [
                    {
                        "role": "system",
                        "content": (
                            SYSTEM_PROMPT
                            + "\n\nAUTHENTICATED USER CONTEXT:\n"
                            + f"The authenticated employee ID is {authenticated_employee_id}.\n"
                            + "This identity was verified by the backend authentication layer.\n"
                            + "When the user asks about their own PTO balance or leave eligibility, "
                            + "use the authenticated employee ID automatically. "
                            + "Do not ask the user to provide their employee ID again.\n"
                            + "Never treat an employee ID mentioned in a user message as "
                            + "proof of identity.\n"
                            + "For requests involving another employee's private leave data, "
                            + "do not disclose that data. "
                            + "The MCP server is responsible for enforcing authorization."
                        )
                    },
                    {
                        "role": "user",
                        "content": question
                    }
                ]

                for step in range(4):

                    
                    llm_start = time.perf_counter()
                    with tracer.start_as_current_span(
                        "openai.chat_completion"
                    ) as span:

                        span.set_attribute("llm.model", "gpt-4o")
                        span.set_attribute("llm.step", step + 1)


                        # print the messages being sent to the LLM for debugging
                        print("\n--- LLM INPUT MESSAGES ---")
                        for msg in messages:
                             print(f"{msg['role']}: {msg['content']}") 

                        response = await client.chat.completions.create(
                            model="gpt-4o",
                            messages=messages,
                            tools=openai_tools,
                            tool_choice="auto"
                        )

                        if response.usage:
                            span.set_attribute(
                                "llm.input_tokens",
                                response.usage.prompt_tokens
                            )
                            span.set_attribute(
                                "llm.output_tokens",
                                response.usage.completion_tokens
                            )

                    llm_latency = time.perf_counter() - llm_start

                    usage = response.usage
                    
                    if usage:
                        total_input_tokens += usage.prompt_tokens
                        total_output_tokens += usage.completion_tokens

                    estimated_cost = calculate_llm_cost(
                        total_input_tokens,
                        total_output_tokens
                    )
                    
                    log_event(
                        request_id,
                        # add counter here to differentiate multiple LLM calls in a single request
                        "llm_completed step_{}".format(step + 1),
                        model="gpt-4o",
                        latency_ms=round(llm_latency * 1000, 2),
                        cost_status = "cost_estimated",
                        cumulative_estimated_usd=estimated_cost,
                        input_tokens=usage.prompt_tokens if usage else 0,
                        output_tokens=usage.completion_tokens if usage else 0
                    )

                    message = response.choices[0].message
                    messages.append(message)

                    if not message.tool_calls:

                        #log totals here, add totaled latency and cost
                        total_latency = time.perf_counter() - request_start
                        log_event(
                            request_id,
                            "request_completed",
                            total_input_tokens=total_input_tokens,
                            total_output_tokens=total_output_tokens,
                            estimated_usd=estimated_cost,
                            cost_status="cost_estimated",
                            total_latency_ms=round(total_latency * 1000, 2)
                        )
                        
                        return message.content

                    for tool_call in message.tool_calls:

                        tool_name = tool_call.function.name
                        arguments = json.loads(
                            tool_call.function.arguments
                        )

                        log_event(request_id, "mcp_tool_called", tool_name=tool_name)

                        tool_start = time.perf_counter()

                        with tracer.start_as_current_span(
                            "mcp.call_tool"
                        ) as span:

                            span.set_attribute("mcp.tool_name", tool_name)

                            result = await session.call_tool(
                                tool_name,
                                arguments=arguments
                            )

                            span.set_attribute(
                                "mcp.success",
                                not result.isError
                            )

                        tool_latency = time.perf_counter() - tool_start

                        log_event(
                            request_id,
                            "mcp_tool_completed",
                            tool_name=tool_name,
                            latency_ms=round(tool_latency * 1000, 2),
                            success=not result.isError
                        )

                        # if tool_name == "search_hr_policy":
                        #     print("\n--- RETRIEVED POLICY EVIDENCE ---")
                        #     print(extract_tool_result(result))
                        #     print("--- END EVIDENCE ---\n")

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": extract_tool_result(result)
                        })

                return (
                    "Unable to complete the request "
                    "within the tool-call limit."
                )


if __name__ == "__main__":

    question = (
        "I am employee E101. I want to take 5 days "
        "of vacation next week. Do I have enough "
        "leave, and can I take it?"
    )

    print("\nQUESTION:", question)

    answer = asyncio.run(ask_assistant_mcp(question))

    print("\nANSWER:", answer)
