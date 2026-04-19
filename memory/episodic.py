"""
memory/episodic.py
------------------
Episodic memory: everything that happened, searchable.
Stores events, emails, meetings, agent actions with semantic search.

Uses ChromaDB for vector storage with sentence-transformer embeddings.
"""

import json
import hashlib
from datetime import datetime
from typing import Optional
from loguru import logger

try:
    import chromadb
    from chromadb.utils import embedding_functions
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("ChromaDB not available — EpisodicMemory running in mock mode")


class EpisodicMemory:
    """
    Persistent, searchable memory of everything that happened.
    
    Stores:
    - Email events (received, sent, triaged)
    - Calendar events (attended, prepped for)
    - Commitments (made, completed, missed)
    - Agent actions (what it did and why)
    - User feedback (corrections, approvals)
    
    Queryable via semantic search for relevant context retrieval.
    """

    def __init__(self, persist_dir: str):
        self.persist_dir = persist_dir
        self.collection = None
        self._memory_store = []  # Fallback in-memory store
        
        if CHROMA_AVAILABLE:
            self._init_chroma(persist_dir)

    def _init_chroma(self, persist_dir: str):
        try:
            client = chromadb.PersistentClient(path=persist_dir)
            ef = embedding_functions.DefaultEmbeddingFunction()
            self.collection = client.get_or_create_collection(
                name="episodic_memory",
                embedding_function=ef,
                metadata={"description": "Personal AI Chief of Staff episodic memory"}
            )
            logger.info(f"EpisodicMemory initialized: {self.collection.count()} existing memories")
        except Exception as e:
            logger.error(f"ChromaDB init failed: {e}")
            self.collection = None

    async def store(self, event: dict) -> str:
        """
        Store an event in episodic memory.
        Returns the memory ID.
        """
        timestamp = event.get("timestamp", datetime.now().isoformat())
        event_id = hashlib.md5(
            f"{event.get('type', 'event')}_{timestamp}_{str(event)[:50]}".encode()
        ).hexdigest()[:16]

        # Build searchable text representation
        text = self._event_to_text(event)
        
        metadata = {
            "type": event.get("type", "unknown"),
            "timestamp": timestamp,
            "id": event_id
        }

        if self.collection:
            try:
                self.collection.add(
                    ids=[event_id],
                    documents=[text],
                    metadatas=[metadata]
                )
            except Exception as e:
                if "already exists" not in str(e):
                    logger.error(f"Failed to store in ChromaDB: {e}")
        else:
            self._memory_store.append({
                "id": event_id,
                "text": text,
                "metadata": metadata,
                "raw": event
            })

        return event_id

    async def search(self, query: str, n_results: int = 5) -> list[dict]:
        """
        Semantic search over episodic memory.
        Returns list of relevant memories.
        """
        if self.collection and self.collection.count() > 0:
            try:
                results = self.collection.query(
                    query_texts=[query],
                    n_results=min(n_results, self.collection.count())
                )
                
                memories = []
                for i, doc in enumerate(results["documents"][0]):
                    memories.append({
                        "text": doc,
                        "metadata": results["metadatas"][0][i],
                        "relevance": 1 - results["distances"][0][i]
                    })
                return memories
            except Exception as e:
                logger.error(f"ChromaDB search failed: {e}")
        
        # Fallback: simple string matching
        query_lower = query.lower()
        matches = [
            m for m in self._memory_store
            if any(word in m["text"].lower() for word in query_lower.split())
        ]
        return [{"text": m["text"], "metadata": m["metadata"], "relevance": 0.5} 
                for m in matches[:n_results]]

    def _event_to_text(self, event: dict) -> str:
        """Convert an event dict to searchable text."""
        event_type = event.get("type", "event")
        timestamp = event.get("timestamp", "")
        
        if event_type == "email":
            return (f"Email from {event.get('from', '')} about '{event.get('subject', '')}' "
                   f"on {timestamp}. Urgency: {event.get('urgency', 'unknown')}. "
                   f"Content: {event.get('snippet', '')[:200]}")
        
        elif event_type == "commitment":
            return (f"Commitment: {event.get('description', '')} "
                   f"by {event.get('committed_by', '')} to {event.get('committed_to', '')} "
                   f"due {event.get('due_date', event.get('due_relative', 'unknown'))}. "
                   f"Status: {event.get('status', 'pending')}")
        
        elif event_type == "meeting":
            return (f"Meeting: {event.get('title', '')} on {timestamp} "
                   f"with {', '.join(event.get('attendees', [])[:5])}. "
                   f"Notes: {event.get('notes', '')[:200]}")
        
        elif event_type == "agent_cycle":
            results = event.get("results", {})
            return (f"Agent cycle on {timestamp}: "
                   f"triaged {results.get('emails_triaged', 0)} emails, "
                   f"found {results.get('commitments_found', 0)} commitments, "
                   f"sent {results.get('notifications_sent', 0)} notifications")
        
        else:
            return json.dumps(event)[:500]