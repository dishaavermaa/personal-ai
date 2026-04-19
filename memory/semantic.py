"""
memory/semantic.py
------------------
Semantic memory: facts about people, projects, and preferences.
Persists structured knowledge about the user's world.
"""

import json
import os
from datetime import datetime
from typing import Optional
from loguru import logger

try:
    import chromadb
    from chromadb.utils import embedding_functions
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False


class SemanticMemory:
    """
    Stores structured facts that persist over time:
    - Contact profiles (who people are, their role, history)
    - Project context (what each project is, stakeholders, status)
    - User preferences (communication style per person, recurring patterns)
    - Organisational knowledge (team structure, reporting lines)
    """

    def __init__(self, persist_dir: str):
        self.persist_dir = persist_dir
        self.collection = None
        self._store = {}  # Fallback

        if CHROMA_AVAILABLE:
            self._init_chroma(persist_dir)

    def _init_chroma(self, persist_dir: str):
        try:
            client = chromadb.PersistentClient(path=persist_dir)
            ef = embedding_functions.DefaultEmbeddingFunction()
            self.collection = client.get_or_create_collection(
                name="semantic_memory",
                embedding_function=ef
            )
            logger.info("SemanticMemory initialized")
        except Exception as e:
            logger.error(f"SemanticMemory ChromaDB init failed: {e}")

    async def store_contact(self, email: str, data: dict) -> str:
        """Store or update a contact profile."""
        contact_id = f"contact_{email.replace('@', '_').replace('.', '_')}"
        text = (
            f"Contact: {data.get('name', email)} ({email}). "
            f"Role: {data.get('role', 'unknown')}. "
            f"Company: {data.get('company', 'unknown')}. "
            f"Notes: {data.get('notes', '')}. "
            f"Relationship: {data.get('relationship', 'professional')}."
        )
        
        if self.collection:
            try:
                self.collection.upsert(
                    ids=[contact_id],
                    documents=[text],
                    metadatas=[{"type": "contact", "email": email, **data}]
                )
            except Exception as e:
                logger.error(f"Failed to store contact: {e}")
        else:
            self._store[contact_id] = {"text": text, "data": data}
        
        return contact_id

    async def get_contact(self, email: str) -> Optional[dict]:
        """Retrieve a contact by email."""
        contact_id = f"contact_{email.replace('@', '_').replace('.', '_')}"
        
        if self.collection:
            try:
                result = self.collection.get(ids=[contact_id])
                if result["metadatas"]:
                    return result["metadatas"][0]
            except Exception:
                pass
        
        return self._store.get(contact_id, {}).get("data")

    async def search(self, query: str, n_results: int = 5) -> list[dict]:
        """Search semantic memory."""
        if self.collection and self.collection.count() > 0:
            try:
                results = self.collection.query(
                    query_texts=[query],
                    n_results=min(n_results, self.collection.count())
                )
                return [
                    {"text": doc, "metadata": meta}
                    for doc, meta in zip(results["documents"][0], results["metadatas"][0])
                ]
            except Exception as e:
                logger.error(f"Semantic search failed: {e}")
        
        return []