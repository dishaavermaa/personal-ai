"""
memory/voice_profile.py
------------------------
Learns the user's writing style from their sent emails.
Used by EmailDrafter to generate replies that sound like the user.

Learns:
- Average sentence length
- Vocabulary preferences
- Greeting/sign-off patterns
- Formality level with different contacts
- How they say yes / how they say no
- Emoji usage, punctuation habits
"""

import json
import os
import re
from collections import Counter
from dataclasses import dataclass, asdict
from typing import Optional
from openai import OpenAI
from loguru import logger


ANALYSIS_PROMPT = """Analyse these email samples to build a voice profile for this person's writing style.

Emails:
{emails}

Return a JSON object with these fields:
- avg_sentence_length: average words per sentence (integer)
- avg_email_length: average words per email (integer)
- formality: "formal" | "semi-formal" | "casual"
- preferred_words: list of 10 words/phrases they use often
- avoided_words: list of words they never use (e.g. "utilize", "leverage", "synergy")
- greeting_patterns: list of typical greetings (e.g. ["Hey,", "Hi,", "Morning,"])
- signoff_patterns: list of typical sign-offs (e.g. ["Thanks", "Best", "Cheers"])
- uses_emoji: boolean
- punctuation_style: "minimal" | "normal" | "expressive"
- how_they_say_yes: example phrase
- how_they_say_no: example phrase
- summary: 2-3 sentence description of their writing style

Return ONLY valid JSON.
"""


@dataclass
class VoiceProfileData:
    avg_sentence_length: int = 14
    avg_email_length: int = 80
    formality: str = "semi-formal"
    preferred_words: list = None
    avoided_words: list = None
    greeting_patterns: list = None
    signoff_patterns: list = None
    uses_emoji: bool = False
    punctuation_style: str = "normal"
    how_they_say_yes: str = "Sure, happy to help."
    how_they_say_no: str = "I don't think I'll be able to make that work."
    summary: str = "Professional but friendly. Concise and direct."
    trained_on: int = 0  # Number of emails trained on
    last_updated: str = ""

    def __post_init__(self):
        self.preferred_words = self.preferred_words or ["thanks", "happy to", "appreciate"]
        self.avoided_words = self.avoided_words or ["utilize", "leverage", "per my last email"]
        self.greeting_patterns = self.greeting_patterns or ["Hey,", "Hi,"]
        self.signoff_patterns = self.signoff_patterns or ["Thanks", "Best"]


class VoiceProfile:
    def __init__(self, profile_path: str):
        self.profile_path = profile_path
        self.profile_file = os.path.join(profile_path, "voice_profile.json")
        os.makedirs(profile_path, exist_ok=True)
        self._profile: Optional[VoiceProfileData] = None

    async def get_profile(self) -> dict:
        """Load the voice profile, or return defaults."""
        if self._profile:
            return asdict(self._profile)
        
        if os.path.exists(self.profile_file):
            try:
                with open(self.profile_file, "r") as f:
                    data = json.load(f)
                    self._profile = VoiceProfileData(**data)
                    return asdict(self._profile)
            except Exception as e:
                logger.error(f"Failed to load voice profile: {e}")
        
        # Return defaults
        self._profile = VoiceProfileData()
        return asdict(self._profile)

    async def train(self, sent_emails: list[dict], client: OpenAI) -> dict:
        """
        Train voice profile from a list of sent emails.
        
        sent_emails: list of {"subject": str, "body": str, "to": str}
        
        Returns updated profile dict.
        """
        if len(sent_emails) < 5:
            logger.warning("Too few emails to build meaningful voice profile (need 5+)")
            return await self.get_profile()

        # Sample up to 50 emails for analysis
        sample = sent_emails[:50]
        email_text = "\n\n---\n\n".join([
            f"To: {e.get('to', '')}\nSubject: {e.get('subject', '')}\n{e.get('body', '')[:500]}"
            for e in sample
        ])

        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                max_tokens=1000,
                messages=[{
                    "role": "user",
                    "content": ANALYSIS_PROMPT.format(emails=email_text[:8000])
                }]
            )
            
            raw = response.choices[0].message.content.strip()
            raw = re.sub(r"^```json\n?", "", raw)
            raw = re.sub(r"\n?```$", "", raw)
            
            profile_data = json.loads(raw)
            profile_data["trained_on"] = len(sent_emails)
            profile_data["last_updated"] = __import__("datetime").datetime.now().isoformat()
            
            self._profile = VoiceProfileData(**{
                k: v for k, v in profile_data.items() 
                if k in VoiceProfileData.__dataclass_fields__
            })
            
            # Persist
            with open(self.profile_file, "w") as f:
                json.dump(asdict(self._profile), f, indent=2)
            
            logger.info(f"Voice profile trained on {len(sent_emails)} emails")
            return asdict(self._profile)
            
        except Exception as e:
            logger.error(f"Voice profile training failed: {e}")
            return await self.get_profile()

    async def update_from_edit(self, original_draft: str, user_edit: str):
        """
        Learn from the user editing a draft.
        Updates the profile based on what they changed.
        """
        # This is a simplified version — a full implementation would
        # diff the original and edited versions to extract style signals
        logger.info("Updating voice profile from user edit")
        # TODO: implement diff-based learning