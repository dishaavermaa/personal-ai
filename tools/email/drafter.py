"""
tools/email/drafter.py
----------------------
Drafts email replies in the user's learned voice.
Reads the voice profile and generates contextually appropriate replies.
"""

import re
from openai import OpenAI
from loguru import logger
from memory.voice_profile import VoiceProfile


DRAFT_SYSTEM = """You are drafting an email reply on behalf of {user_name}.

VOICE PROFILE (learned from their sent emails):
{voice_profile}

RULES:
- Match their exact writing style, vocabulary, and tone
- Use their typical greeting and sign-off patterns
- Keep sentence length consistent with their profile
- Adjust formality based on the relationship with this sender
- NEVER sound like an AI — sound like a human who happens to write like {user_name}
- Draft should be a starting point the user will edit, not a finished product

The user wants to: {intent}

Email being replied to:
From: {sender}
Subject: {subject}
Body: {original_body}
"""


class EmailDrafter:
    def __init__(self, config: dict):
        self.config = config
        self.client = OpenAI(api_key=config["openai_api_key"])
        self.voice_profile = VoiceProfile(config.get("voice_profile_path", "./data/voice_profile"))

    async def draft(
        self,
        email_id: str,
        intent: str,
        tone: str = "casual",
        original_email: dict = None
    ) -> dict:
        """
        Draft a reply to an email.
        
        Returns dict with:
        - draft: the email text
        - subject: suggested subject line
        - confidence: how well this matches the voice profile
        - notes: what the drafter noticed/did
        """
        
        profile = await self.voice_profile.get_profile()
        user_name = self.config.get("user_name", "User")
        
        original = original_email or {}
        
        system_prompt = DRAFT_SYSTEM.format(
            user_name=user_name,
            voice_profile=profile.get("summary", "Professional but friendly tone. Concise replies."),
            intent=intent,
            sender=original.get("from", "the sender"),
            subject=original.get("subject", ""),
            original_body=original.get("body", "")
        )
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                max_tokens=800,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Draft the reply. Tone: {tone}. Intent: {intent}"}
                ]
            )
            
            draft_text = response.choices[0].message.content
            
            # Analyse how well this matches the voice profile
            confidence = self._score_voice_match(draft_text, profile)
            
            return {
                "email_id": email_id,
                "draft": draft_text,
                "subject": f"Re: {original.get('subject', '')}",
                "confidence": confidence,
                "status": "draft",
                "notes": f"Drafted in {tone} tone matching your voice profile",
                "requires_approval": True  # Always require approval before sending
            }
            
        except Exception as e:
            logger.error(f"Draft failed: {e}")
            return {
                "email_id": email_id,
                "draft": f"[Draft generation failed: {e}]",
                "confidence": 0.0,
                "status": "error"
            }

    def _score_voice_match(self, draft: str, profile: dict) -> float:
        """
        Estimate how well the draft matches the user's voice profile.
        Simple heuristic-based scoring.
        """
        score = 0.7  # Base score
        
        avg_sentence_length = profile.get("avg_sentence_length", 15)
        sentences = [s.strip() for s in draft.split(".") if s.strip()]
        if sentences:
            draft_avg = sum(len(s.split()) for s in sentences) / len(sentences)
            length_diff = abs(draft_avg - avg_sentence_length) / avg_sentence_length
            score -= min(0.2, length_diff * 0.5)

        preferred_words = profile.get("preferred_words", [])
        for word in preferred_words:
            if word.lower() in draft.lower():
                score += 0.02

        return round(min(0.99, max(0.5, score)), 2)