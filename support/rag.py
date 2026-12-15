import os

from pypdf import PdfReader

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction


# initialize chromadb client
client = chromadb.PersistentClient(path="./chromadb")

embedding_fn = DefaultEmbeddingFunction()

# get or create collection
collection = client.get_or_create_collection(
    name="shadrag",
    embedding_function=embedding_fn,
)


def chunk_text(text, size=1000):
    # chunks = [hello world]

    words = text.split()
    chunks = []
    current_chunk = []
    current_size = 0

    for word in words:
        current_chunk.append(word)
        current_size += len(word) +1

        if current_size >= size:
            chunks.append(" ".join(current_chunk))
            current_chunk = []
            current_size = 0

    if current_chunk:
        chunks.append(" ".join(current_chunk))
    
    return chunks


def load_documents():
    docs_path = "docs/policy/"

    documents = []
    ids = []

    for filename in os.listdir(docs_path):
        if filename.endswith(".pdf"):
            # filepath: docs/policy/refund_policy.pdf
            filepath = os.path.join(docs_path, filename)
            reader = PdfReader(filepath)
            
            raw_text = ""
            for page in reader.pages:
                raw_text += page.extract_text()

            chunks = chunk_text(raw_text, size=1000)

            for i, chunk in enumerate(chunks):
                documents.append(chunk)
                ids.append(f"{filename}_{i}")

    if documents:
        collection.add(documents=documents, ids=ids)

    print(f"Loaded {len(documents)} chunks into ChromaDB")
    
        

def search_knowledge_base(query):
    results = collection.query(query_texts=[query], n_results=3)

    if not results["documents"][0]:
        return "No relevant information found in company documents."
    
    matched_chunks = results["documents"][0]
    return "\n\n".join(matched_chunks)
