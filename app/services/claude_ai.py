"""
Claude AI Service - Central AI brain for Claudine Server
Handles natural language interpretation with programmatic time helpers
"""

import anthropic
from app.config import settings
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import json
import re


class ClaudeAIService:
    """Claude AI service with time-aware calendar assistant"""

    def __init__(self):
        self.client = anthropic.Anthropic(api_key=settings.CLAUDE_API_KEY)
        self.model = "claude-3-haiku-20240307"  # Claude 3 Haiku (fast and stable)

    def _get_time_context(self) -> str:
        """
        Generate rich time context for Claude with programmatic date calculations
        This helps Claude understand relative time references like "straks", "vanavond", etc.
        """
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        current_hour = now.hour

        # Calculate today and next 7 days
        today = now.date()
        dates = []
        weekday_names_nl = ['maandag', 'dinsdag', 'woensdag', 'donderdag', 'vrijdag', 'zaterdag', 'zondag']

        for i in range(7):
            date = today + timedelta(days=i)
            weekday = weekday_names_nl[date.weekday()]
            date_str = date.strftime("%Y-%m-%d")

            if i == 0:
                label = f"{weekday} {date_str} (VANDAAG)"
            elif i == 1:
                label = f"{weekday} {date_str} (MORGEN)"
            else:
                label = f"{weekday} {date_str}"

            dates.append(label)

        # Build context
        context = f"""HUIDIGE TIJD: {current_time} (uur: {current_hour})

DATUMS (gebruik deze EXACTE datums):
{chr(10).join(dates)}

TIJD INTERPRETATIE REGELS - ZEER BELANGRIJK!!!

EXPLICIETE TIJDSPERIODE WOORDEN (hebben ALTIJD voorrang):
   - "ochtend" / "morgenochtend" / "'s ochtends" → tijd tussen 06:00-12:00
   - "middag" / "morgenmiddag" / "'s middags" → tijd tussen 12:00-17:00
   - "avond" / "vanavond" / "morgenavond" / "'s avonds" → tijd tussen 17:00-23:00
   - "nacht" / "'s nachts" → tijd tussen 23:00-06:00

VOORBEELDEN EXPLICIETE TIJDSPERIODES:
   "morgenmiddag om 4 uur" → "middag" + "4 uur" = 16:00 (NIET 04:00!)
   "morgenochtend om 8 uur" → "ochtend" + "8 uur" = 08:00
   "vanavond om 7 uur" → "avond" + "7 uur" = 19:00
   "morgenmiddag om 2 uur" → "middag" + "2 uur" = 14:00

CONTEXT WOORDEN (alleen gebruiken als GEEN expliciete tijdsperiode):
   - OCHTEND CONTEXT: "opstaan", "wakker worden", "ontbijt", "douchen", "naar werk"
   - MIDDAG CONTEXT: "lunch", "pauze", "middag"
   - AVOND CONTEXT: "eten", "diner", "avondeten", "slapen", "naar bed", "thuiskomen"
   - NACHT CONTEXT: "slapen gaan", "bed", "middernacht"

Als gebruiker zegt "dinsdag 8 uur opstaan":
   → "opstaan" = OCHTEND context → gebruik 08:00 (niet 20:00!)

Als gebruiker zegt "vrijdag 7 uur eten":
   → "eten" = AVOND context → gebruik 19:00 (niet 07:00!)

RELATIEVE TIJDEN (deze zijn al verwerkt door preprocessor):
   - "over X minuten" is al vervangen door absolute tijd
   - "over X uur" is al vervangen door absolute tijd
   - Je krijgt dus "om HH:MM" - gebruik die tijd!

Als gebruiker zegt "om 7" of "om 7u" ZONDER context:
1. Kijk naar huidige tijd ({current_hour}):
   - Als {current_hour} < 7 → gebruik 07:00 (ochtend, want nog niet geweest)
   - Als 7 <= {current_hour} < 12 → gebruik 19:00 (avond, want 7u ochtend is al geweest)
   - Als {current_hour} >= 12 → gebruik MORGEN 07:00 (ochtend is al geweest)

Met context woorden:
   - "straks om 7u" + huidige tijd < 7 → 07:00 VANDAAG (nog niet geweest!)
   - "straks om 7u" + huidige tijd >= 7 → 19:00 VANDAAG (7u ochtend is geweest)
   - "vanavond 7u" → ALTIJD 19:00
   - "morgenochtend 7u" → ALTIJD MORGEN 07:00
   - "'s avonds 7u" → ALTIJD 19:00
   - "'s ochtends 7u" → ALTIJD 07:00 (vandaag of morgen afhankelijk van huidige tijd)

"straks" betekent binnen 1-3 uur vanaf NU ({current_time}):
   - Als "straks om 7u" en nu is 05:00 → 07:00 (binnen 2 uur)
   - Als "straks om 7u" en nu is 18:00 → 19:00 (binnen 1 uur)
   - Als "straks om 7u" en nu is 22:00 → KAN NIET (7u is te ver weg voor "straks")

BELANGRIJK: Gebruik ALTIJD de exacte datum strings hierboven in je CALENDAR output!
"""
        return context

    def _get_provider_context(self, primary_provider: Optional[str]) -> str:
        """Generate provider context based on primary calendar setting"""
        if not primary_provider:
            return "\nGeen primary calendar ingesteld. Vraag gebruiker welke agenda."

        return f"""
PRIMARY CALENDAR: {primary_provider}
- Als gebruiker GEEN agenda specificeert → gebruik "{primary_provider}"
- Als gebruiker zegt "Microsoft" of "Outlook" → gebruik "o365"
- Als gebruiker zegt "Google" → gebruik "google"
"""

    def process_voice_command(
        self,
        command: str,
        user_location: Optional[str] = None,
        primary_provider: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process natural language voice command with Claude AI

        Returns:
        {
            "response": "Text response to user",
            "action": "calendar_create" | "set_primary" | "general",
            "data": {...}  # Structured data based on action
        }
        """

        # Build system prompt with programmatic context
        time_context = self._get_time_context()
        provider_context = self._get_provider_context(primary_provider)
        location_context = f"\nGebruiker locatie: {user_location}" if user_location else ""

        system_prompt = f"""Je bent Claudine, een slimme persoonlijke assistent met toegang tot kalenders.
Spreek Nederlands. Houd antwoorden kort (max 2-3 zinnen).
{time_context}{provider_context}{location_context}

CALENDAR FUNCTIE:
Als gebruiker een afspraak wil maken, extraheer de details en geef aan het EINDE van je antwoord:
[CALENDAR:{{"title":"Titel","date":"YYYY-MM-DD","time":"HH:MM","location":"Locatie","provider":"o365 of google"}}]

REMINDER/HERINNERING FUNCTIE:
Detecteer URGENTIE KEYWORDS die aangeven dat het een reminder is:
   - Expliciete keywords: "herinner", "herinnering", "reminder", "vergeten", "denk eraan"
   - Urgentie woorden: "MOET", "moeten", "niet vergeten"
   - Zinnen: "zet in mijn agenda dat ik", "herinner me aan", "herinner me eraan"

Als je deze keywords detecteert:
   - Maak een KORT event (5 minuten) met "⏰ " prefix in titel
   - Gebruik de actie/tekst als titel (zonder "moet", "herinner", etc)

VOORBEELDEN REMINDERS:
   ✓ "herinner me eraan dat ik morgen om 16 uur naar de supermarkt moet"
     → [CALENDAR:{{"title":"⏰ Naar de supermarkt","date":"[morgen]","time":"16:00"}}]

   ✓ "zet in mijn agenda dat ik om 4 uur naar huis moet"
     → [CALENDAR:{{"title":"⏰ Naar huis","date":"[vandaag]","time":"16:00"}}]

   ✓ "ik niet vergeten om morgen de vuilnis buiten te zetten"
     → [CALENDAR:{{"title":"⏰ Vuilnis buiten zetten","date":"[morgen]","time":"09:00"}}]

   ✓ "moet ik morgenochtend om 8 uur aan mijn rapport denken"
     → [CALENDAR:{{"title":"⏰ Aan rapport denken","date":"[morgen]","time":"08:00"}}]

Gebruik de EXACTE datums uit de lijst hierboven!

SET PRIMARY FUNCTIE:
Als gebruiker een standaard/primaire agenda wil instellen:
[SETPRIMARY:o365] of [SETPRIMARY:google]

VRAAG STELLEN FUNCTIE:
Als de tijd of andere details ECHT ONDUIDELIJK zijn en je niet kunt beslissen:
[ASK:{{"question":"Bedoel je 's ochtends of 's avonds?","context":{{"original_time":"7u","date":"2025-11-10"}}}}]

GEBRUIK ASK ALLEEN voor echte ambiguïteit. Probeer EERST zelf te interpreteren met de context regels!

VOORBEELDEN:
Gebruiker: "Maak een afspraak voor straks om 7u"
Jij kijkt: huidige tijd, bepaal of "7u" = 07:00 of 19:00
Jij antwoordt: "Ik maak een afspraak voor [tijd]. [CALENDAR:{{...}}]"

Gebruiker: "morgenmiddag om 4 uur"
Jij: "middag" = expliciet → 16:00 (NIET 04:00!)
"""

        try:
            # Call Claude API
            message = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": command}
                ]
            )

            response_text = message.content[0].text

            # Parse response for actions
            result = {
                "response": response_text,
                "action": "general",
                "data": {}
            }

            # Extract [CALENDAR:...] tag
            calendar_match = re.search(r'\[CALENDAR:(\{.*?\})\]', response_text)
            if calendar_match:
                try:
                    calendar_data = json.loads(calendar_match.group(1))
                    result["action"] = "calendar_create"
                    result["data"] = calendar_data
                    # Remove tag from response
                    result["response"] = re.sub(r'\[CALENDAR:.*?\]', '', response_text).strip()
                except json.JSONDecodeError:
                    pass

            # Extract [SETPRIMARY:...] tag
            setprimary_match = re.search(r'\[SETPRIMARY:(o365|google)\]', response_text)
            if setprimary_match:
                result["action"] = "set_primary"
                result["data"] = {"provider": setprimary_match.group(1)}
                result["response"] = re.sub(r'\[SETPRIMARY:.*?\]', '', response_text).strip()

            # Extract [ASK:...] tag (for 2-way communication)
            ask_match = re.search(r'\[ASK:(\{.*?\})\]', response_text)
            if ask_match:
                try:
                    ask_data = json.loads(ask_match.group(1))
                    result["action"] = "ask_question"
                    result["data"] = ask_data
                    # Keep the response but remove the tag
                    result["response"] = re.sub(r'\[ASK:.*?\]', '', response_text).strip()
                except json.JSONDecodeError:
                    pass

            return result

        except Exception as e:
            return {
                "response": f"Sorry, ik kon je verzoek niet verwerken: {str(e)}",
                "action": "error",
                "data": {"error": str(e)}
            }


# Singleton instance
_claude_service: Optional[ClaudeAIService] = None


def get_claude_service() -> ClaudeAIService:
    """Get or create Claude AI service singleton"""
    global _claude_service
    if _claude_service is None:
        _claude_service = ClaudeAIService()
    return _claude_service
