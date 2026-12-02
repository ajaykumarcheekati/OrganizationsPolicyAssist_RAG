import os
from openai import OpenAI


def call_openai_api():
    api_key = os.getenv("OPENAI_API_KEY")
    client = OpenAI(api_key=api_key)

    response = client.responses.create(
        model="gpt-4o-mini",
        instructions="You are a helpful assistant.",
        input="Explain RAG in one sentence.",
    )

    # print new line

    print()

    print("SUCCESS:", response.output_text)
    if response.usage is not None:
        print("Input tokens:", response.usage.input_tokens)
        print("Output tokens:", response.usage.output_tokens)


# read hr policy content from a text file
with open("_data/company_hr_policy.txt", "r") as file1:
    hr_policy = file1.read()

# read engineering standards content from a text file
with open("_data/engineering_standards.txt", "r") as file2:
    engineering_standards = file2.read()

# read onboarding guide content from a text file
with open("_data/onboarding_guide.txt", "r") as file3:
    onboarding_guide = file3.read()

# read product knnowledge base content from a text file
with open("_data/product_knowledge_base.txt", "r") as file4:
    product_knowledge_base = file4.read()

# read security policy content from a text file
with open("_data/security_policy.txt", "r") as file5:
    security_policy = file5.read()



# Chunk documents for RAG processing
def naive_chunk_documents(text, source_name):
    #split on double new lines to create chunks
    paragraph = text.strip().split("\n\n")
    chunks = []

    for para in paragraph:
        para = para.strip()
        if len(para) < 50:
            continue  # Skip small paragraphs

        if para.startswith("=="):
            continue  # Skip section headers

        chunk = {
            "text": para,
            "source": source_name
        }
        chunks.append(chunk)

    return chunks


# chunk the HR policy content into smaller pieces for RAG processing
hr_policy_chunks = naive_chunk_documents(hr_policy, "Company HR Policy")
print("HR Policy Chunks:", len(hr_policy_chunks))

# chunk the engineering standards content into smaller pieces for RAG processing
engineering_standards_chunks = naive_chunk_documents(engineering_standards, "Engineering Standards")

# chunk the onboarding guide content into smaller pieces for RAG processing
onboarding_guide_chunks = naive_chunk_documents(onboarding_guide, "Onboarding Guide")

# chunk the product knowledge base content into smaller pieces for RAG processing
product_knowledge_base_chunks = naive_chunk_documents(product_knowledge_base, "Product Knowledge Base")

# chunk the security policy content into smaller pieces for RAG processing
security_policy_chunks = naive_chunk_documents(security_policy, "Security Policy")

all_chunks = hr_policy_chunks + engineering_standards_chunks + onboarding_guide_chunks + product_knowledge_base_chunks + security_policy_chunks

# Storing chunks in chromadb for RAG processing
import chromadb

chromadb_client = chromadb.PersistentClient(
    path="./chroma_db"
)

collection = chromadb_client.get_or_create_collection("company_documents")

documents = []
ids = []
metadatas = []

for i, chunk in enumerate(all_chunks):
    documents.append(chunk["text"])
    ids.append(f"doc_{i}")
    metadatas.append({"source": chunk["source"]})

# print the first document chunk, ID, and metadata for verification
print(documents[0])  # Print the first document chunk for verification
print(ids[0])  # Print the first document ID for verification
print(metadatas[0])  # Print the first document metadata for verification

# Store the chunks in ChromaDB
print("Storing chunks in ChromaDB...")
collection.add(
    documents=documents,    
    ids=ids,
    metadatas=metadatas
)

# check if the chunks are stored in ChromaDB from the collection company_documents
print("Checking stored chunks in ChromaDB...")
results = chromadb_client.get_collection("company_documents").get()
print("Number of stored chunks:", len(results['ids']))


# build a RAG query function to retrieve relevant chunks from ChromaDB based on a user query
def rag_query(user_query, top_k=3):
    # retrieve relevant chunks from ChromaDB based on the user query
    results = collection.query(
        query_texts=[user_query],
        n_results=top_k
    )

    # extract the retrieved chunks and their sources
    retrieved_chunks = []
    for i in range(len(results['documents'][0])):
        chunk_text = results['documents'][0][i]
        chunk_source = results['metadatas'][0][i]['source']
        retrieved_chunks.append((chunk_text, chunk_source))

    return retrieved_chunks


# Example usage of the RAG query function
user_query = "What is the Password Requirements?"
retrieved_chunks = rag_query(user_query)
print("Retrieved Chunks:")
for chunk_text, chunk_source in retrieved_chunks:
    print(f"Source: {chunk_source}\nChunk: {chunk_text}\n")


#ask llm to answer the user query based on the retrieved chunks
def answer_query_with_llm(user_query, retrieved_chunks):
    # combine the retrieved chunks into a single context string
    context = "\n\n".join([f"Source: {source}\n{chunk}" for chunk, source in retrieved_chunks])

    # create a prompt for the LLM
    prompt = f"you are helpful assistant that answer the following question based only on the provided context. \n if the context does not contain the information needed to answer the question, please say so. do not generate any text outside of the provided context. do not assume anything beyond the provided context. \n\nContext:\n{context}\n\nQuestion: {user_query}\n\nAnswer:"

    # call the OpenAI API to get the answer
    api_key = os.getenv("OPENAI_API_KEY")
    client = OpenAI(api_key=api_key)

    response = client.responses.create(
        model="gpt-4o-mini",
        instructions="You are a helpful assistant.",
        input=prompt,
    )

    return response.output_text

# Example usage of the answer_query_with_llm function
answer = answer_query_with_llm(user_query, retrieved_chunks)
print("Answer from LLM:")
print(answer)
