"""Offline workflow regressions: real LangGraph/SQLite; fake LLM and MCP.

Run from backend with your existing project dependencies installed.
No API calls, real employee data, or actual leave writes.
"""
import importlib
import json
import os
import tempfile
import unittest
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class TestPTOWorkflow(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, {
            "OPENAI_API_KEY": "test-not-a-real-key",
            "CHAT_CHECKPOINT_DB_PATH": str(Path(self.temp.name) / "test.db"),
        })
        env.start()
        self.addCleanup(env.stop)
        self.module = importlib.import_module("app.agents.enterprise_hr_agent")
        from langchain_core.messages import AIMessage
        self.AIMessage = AIMessage
        self.balances = {"E101": 7, "E102": 2}
        self.tool_calls = []
        self.classifier_inputs = []
        self.classifier_answers = {}
        self.fail_balance = False
        self.wrong_identity = False

        async def rewrite(messages):
            current = json.loads(messages[-1].content)["current_question"]
            return SimpleNamespace(question=current)

        async def classify(messages):
            payload = json.loads(messages[-1].content)
            self.classifier_inputs.append(payload)
            expected = self.classifier_answers[payload["current_question"]]
            return self.module.HRIntent(**expected)

        async def explain(messages):
            payload = json.loads(messages[-1].content)
            if "shortfall_days" in payload:
                return self.AIMessage(content="The supplied policy does not establish unpaid leave approval (Restrictions, p. 7). Ask HR.")
            return self.AIMessage(content="Manager approval and business coverage apply (Planning and Scheduling PTO, p. 6).")

        @asynccontextmanager
        async def fake_session(employee_id):
            async def call_tool(name, arguments):
                self.tool_calls.append((employee_id, name, dict(arguments)))
                if name == "check_employee_leave_eligibility":
                    if self.fail_balance:
                        raise RuntimeError("Simulated MCP failure")
                    self.assertEqual(arguments["employee_id"], employee_id)
                    days = arguments["requested_days"]
                    available = self.balances[employee_id]
                    sufficient = available >= days
                    output = {
                        "employee_id": "E999" if self.wrong_identity else employee_id,
                        "requested_days": days,
                        "available_days": available,
                        "remaining_days_if_approved": available - days if sufficient else None,
                        "sufficient_balance": sufficient,
                        "eligible": sufficient,
                        "reason": "Synthetic test fixture",
                        "approval_status": "NOT_REQUESTED",
                    }
                elif name == "search_hr_policy":
                    output = {"result": [
                        {"section": "Planning and Scheduling PTO", "pages": [6],
                         "text": "Short leave: two weeks recommended; long leave: four weeks recommended. Subject to manager approval."},
                        {"section": "Restrictions", "pages": [7],
                         "text": "Employees cannot take PTO exceeding their accrued balance."}
                    ]}
                else:
                    self.fail(f"Unexpected tool {name}")
                return SimpleNamespace(isError=False, structuredContent=output, content=[])
            yield SimpleNamespace(call_tool=call_tool)

        self._patch("query_rewrite_llm", SimpleNamespace(ainvoke=rewrite))
        self._patch("intent_llm", SimpleNamespace(ainvoke=classify))
        self._patch("llm", SimpleNamespace(bind_tools=lambda tools: None, ainvoke=explain))
        self._patch("get_mcp_session", fake_session)
        self._patch("business_today", lambda: date(2026, 12, 26))

    def _patch(self, name, value):
        patcher = patch.object(self.module, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    async def test_policy_search_result_accepts_mcp_list_and_wrapped_shapes(self):
        evidence = [{
            "section": "Leave planning",
            "pages": [3],
            "text": "Manager approval is required.",
        }]

        direct = self.module.parse_policy_search_result(json.dumps(evidence))
        wrapped = self.module.parse_policy_search_result(
            json.dumps({"result": evidence})
        )

        self.assertEqual(direct, wrapped)

    async def ask(self, question, *, intent, employee="E101", thread="same-id",
                  action="none", days=None, expression=None):
        self.classifier_answers[question] = dict(
            intent=intent, plan_action=action, requested_days=days,
            date_expression=expression,
        )
        return await self.module.ask_enterprise_agent(
            question, authenticated_employee_id=employee, conversation_id=thread
        )

    async def test_e101_draft_updates_and_projects_balance(self):
        reply = await self.ask("Do I have 5 days leaves?", intent="PTO_BALANCE_PROJECTION",
                               action="new", days=5)
        self.assertIn("Current PTO balance: 7 days", reply)
        self.assertIn("Remaining balance if approved: 2 days", reply)

        reply = await self.ask("Can I take them from coming Monday onwards?",
                               intent="PTO_PLANNING", action="update", expression="coming Monday")
        self.assertIn("Proposed start date: 2026-12-28", reply)
        self.assertIn("Requested PTO: 5 days", reply)
        self.assertIn("Notice shortfall: 26 calendar days", reply)

        reply = await self.ask("What if I take only 3 days?", intent="PTO_PLANNING",
                               action="update", days=3)
        self.assertIn("Proposed start date: 2026-12-28", reply)
        self.assertIn("Remaining balance if approved: 4 days", reply)
        self.assertIn("Notice shortfall: 12 calendar days", reply)
        self.assertNotIn("provide the proposed start date", reply)

        reply = await self.ask("What would be my remaining balance?",
                               intent="PTO_BALANCE_PROJECTION", action="update")
        self.assertIn("Remaining balance if approved: 4 days", reply)

        reply = await self.ask("What if I postpone it by one week?", intent="PTO_PLANNING",
                               action="update", expression="postpone it by one week")
        self.assertIn("Proposed start date: 2027-01-04", reply)
        self.assertIn("Notice shortfall: 5 calendar days", reply)
        self.assertIn("Requested PTO: 3 days", reply)

        reply = await self.ask("What is the sick leave policy?", intent="POLICY_INQUIRY")
        self.assertTrue(reply)
        reply = await self.ask("How many PTO days do I have now?", intent="BALANCE_INQUIRY")
        self.assertIn("7 PTO days available", reply)
        self.assertEqual(self.classifier_inputs[-1]["active_pto_draft"], {})

    async def test_employee_isolation_and_loss_of_pay(self):
        await self.ask("Can I take 5 days of PTO?", intent="PTO_PLANNING",
                       action="new", days=5)
        reply = await self.ask("How many PTO days do I have?", intent="BALANCE_INQUIRY",
                               employee="E102")
        self.assertIn("2 PTO days available", reply)
        self.assertEqual(self.classifier_inputs[-1]["active_pto_draft"], {})
        self.assertNotIn("5 days", self.classifier_inputs[-1]["recent_conversation"])

        reply = await self.ask("Can I take one next week?", intent="PTO_PLANNING",
                               employee="E102", action="new", days=1, expression="next week")
        self.assertIn("Please specify the exact start date", reply)
        self.assertNotIn("Proposed start date:", reply)

        reply = await self.ask("3 i wanna take? tell me about how?", intent="PTO_PLANNING",
                               employee="E102", action="update", days=3)
        self.assertIn("insufficient by 1 day", reply)

        reply = await self.ask("loss of pay since i want to take 3?", intent="PTO_PAY_INQUIRY",
                               employee="E102", action="update", days=3)
        self.assertIn("Current PTO balance: 2 days", reply)
        self.assertIn("PTO shortfall: 1 day", reply)
        self.assertIn("does not automatically mean loss of pay", reply)
        self.assertTrue(any(
            emp == "E102" and name == "search_hr_policy"
            and "unpaid leave" in args["question"]
            for emp, name, args in self.tool_calls
        ))

    async def test_new_conversation_isolation_and_fresh_balance(self):
        await self.ask("Can I take 5 days of PTO?", intent="PTO_PLANNING",
                       action="new", days=5)
        self.balances["E101"] = 4
        reply = await self.ask("How many PTO days do I have now?", intent="BALANCE_INQUIRY",
                               thread="new-id")
        self.assertIn("4 PTO days available", reply)
        self.assertEqual(self.classifier_inputs[-1]["active_pto_draft"], {})
        self.assertEqual(self.classifier_inputs[-1]["recent_conversation"], "")

    async def test_balance_failure_and_employee_mismatch_fail_closed(self):
        self.fail_balance = True
        reply = await self.ask("Can I take 5 days?", intent="PTO_PLANNING", action="new", days=5)
        self.assertIn("could not establish", reply)
        self.assertNotIn("sufficient", reply)
        self.fail_balance = False
        self.wrong_identity = True
        reply = await self.ask("What is my balance?", intent="BALANCE_INQUIRY")
        self.assertIn("could not establish", reply)
        self.assertNotIn("7 PTO days", reply)

    async def test_other_employee_inquiry_does_not_call_tools(self):
        reply = await self.ask("What is E102's balance?", intent="OTHER_EMPLOYEE_INQUIRY")
        self.assertIn("cannot disclose", reply)
        self.assertEqual(self.tool_calls, [])


if __name__ == "__main__":
    unittest.main()
