"""
Smart Time Parser - Post-processes Claude's time interpretation
Handles ambiguous times like "7u" which could be 07:00 or 19:00
"""

from datetime import datetime, time as dt_time
import re
from typing import Optional, Tuple


class SmartTimeParser:
    """
    Post-processes time from Claude AI output to handle ambiguous times

    Example:
    - Command: "maak een afspraak voor straks om 7u"
    - Current time: 05:50
    - Claude says: "19:00" (wrong!)
    - Parser corrects to: "07:00" (correct - next 7 o'clock is morning)
    """

    # Context words that indicate time of day
    MORNING_WORDS = ['ochtend', 'ochtendje', 'morgen', "'s ochtends", 'straks', 'zo']
    AFTERNOON_WORDS = ['middag', "'s middags"]
    EVENING_WORDS = ['avond', 'vanavond', "'s avonds"]
    NIGHT_WORDS = ['nacht', 'vannacht', "'s nachts"]

    # Ambiguous hours that could be AM or PM (1-12)
    AMBIGUOUS_HOURS = list(range(1, 13))

    def __init__(self):
        pass

    def parse_and_correct_time(
        self,
        original_command: str,
        claude_time: str,
        current_time: Optional[datetime] = None
    ) -> str:
        """
        Parse and correct ambiguous time from Claude

        Args:
            original_command: Original user command (e.g., "maak een afspraak voor straks om 7u")
            claude_time: Time from Claude (e.g., "19:00")
            current_time: Current datetime (defaults to now)

        Returns:
            Corrected time string in HH:MM format
        """
        if current_time is None:
            current_time = datetime.now()

        # Parse Claude's time
        try:
            claude_hour, claude_minute = self._parse_time_string(claude_time)
        except ValueError:
            # If we can't parse, return as-is
            return claude_time

        # Convert PM hours to AM equivalent for ambiguity check
        # E.g., 19:00 (7 PM) is ambiguous with 07:00 (7 AM)
        base_hour = claude_hour % 12 if claude_hour > 12 else claude_hour

        # Check if the base hour is ambiguous (1-12)
        if base_hour not in self.AMBIGUOUS_HOURS and claude_hour not in self.AMBIGUOUS_HOURS:
            # Not ambiguous (e.g., 00:00), trust Claude
            return claude_time

        # Hour is ambiguous - analyze context
        command_lower = original_command.lower()

        # Detect context words
        has_morning_context = any(word in command_lower for word in self.MORNING_WORDS)
        has_afternoon_context = any(word in command_lower for word in self.AFTERNOON_WORDS)
        has_evening_context = any(word in command_lower for word in self.EVENING_WORDS)
        has_night_context = any(word in command_lower for word in self.NIGHT_WORDS)

        # Explicit context overrides everything
        if has_evening_context or has_night_context:
            # Evening/night context - use PM (12-23 range)
            corrected_hour = base_hour + 12 if base_hour < 12 else base_hour
            return f"{corrected_hour:02d}:{claude_minute:02d}"

        if has_morning_context:
            # Morning context - use AM (0-11 range)
            # base_hour is already 0-12, just use it directly
            corrected_hour = base_hour if base_hour != 12 else 0
            return f"{corrected_hour:02d}:{claude_minute:02d}"

        if has_afternoon_context:
            # Afternoon context - typically 12:00-17:00
            corrected_hour = base_hour + 12 if base_hour < 12 else base_hour
            return f"{corrected_hour:02d}:{claude_minute:02d}"

        # No explicit context - use time-based heuristics
        return self._apply_time_heuristics(
            base_hour,  # Use base hour for heuristics
            claude_minute,
            current_time,
            command_lower
        )

    def _parse_time_string(self, time_str: str) -> Tuple[int, int]:
        """Parse time string to (hour, minute)"""
        # Remove common time indicators
        time_str = time_str.strip().replace('u', '').replace(':', ' ')

        # Try HH:MM format
        match = re.match(r'(\d{1,2}):(\d{2})', time_str)
        if match:
            return int(match.group(1)), int(match.group(2))

        # Try HH MM format
        match = re.match(r'(\d{1,2})\s+(\d{2})', time_str)
        if match:
            return int(match.group(1)), int(match.group(2))

        # Try just HH format
        match = re.match(r'(\d{1,2})', time_str)
        if match:
            return int(match.group(1)), 0

        raise ValueError(f"Cannot parse time: {time_str}")

    def _apply_time_heuristics(
        self,
        hour: int,
        minute: int,
        current_time: datetime,
        command_lower: str
    ) -> str:
        """
        Apply time-based heuristics when no explicit context

        Logic:
        - "straks om 7" at 05:50 → 07:00 (next 7 o'clock is morning)
        - "straks om 7" at 08:00 → 19:00 (next 7 o'clock is evening)
        - "om 7" at 05:50 → 07:00 (morning hasn't happened yet)
        - "om 7" at 10:00 → 19:00 (morning has passed)
        """
        current_hour = current_time.hour

        # Check for "straks" (soon/shortly)
        has_straks = 'straks' in command_lower or 'zo' in command_lower

        if has_straks:
            # "straks" means within 1-3 hours
            # If the requested hour is within 3 hours, use AM, otherwise PM

            # Convert ambiguous hour to both AM and PM options
            am_hour = hour if hour >= 0 else hour + 12
            pm_hour = hour + 12 if hour < 12 else hour

            # Calculate hours until each option
            hours_until_am = (am_hour - current_hour) % 24
            hours_until_pm = (pm_hour - current_hour) % 24

            # "straks" typically means 1-3 hours
            # Choose the option that's closest and within reasonable "straks" range
            if hours_until_am <= 3 and hours_until_am > 0:
                return f"{am_hour:02d}:{minute:02d}"
            elif hours_until_pm <= 3 and hours_until_pm > 0:
                return f"{pm_hour:02d}:{minute:02d}"
            else:
                # Neither is within "straks" range, pick the soonest
                if hours_until_am < hours_until_pm:
                    return f"{am_hour:02d}:{minute:02d}"
                else:
                    return f"{pm_hour:02d}:{minute:02d}"

        # No "straks" - use general heuristics based on current time
        if current_hour < hour:
            # The hour hasn't happened yet today - use AM
            return f"{hour:02d}:{minute:02d}"
        elif current_hour < 12:
            # It's morning, and the requested hour has passed - use PM
            pm_hour = hour + 12 if hour < 12 else hour
            return f"{pm_hour:02d}:{minute:02d}"
        else:
            # It's afternoon/evening - requested hour is tomorrow morning
            # But for now, assume evening of today if hour < 12
            pm_hour = hour + 12 if hour < 12 else hour
            return f"{pm_hour:02d}:{minute:02d}"


# Singleton instance
_time_parser: Optional[SmartTimeParser] = None


def get_time_parser() -> SmartTimeParser:
    """Get singleton time parser instance"""
    global _time_parser
    if _time_parser is None:
        _time_parser = SmartTimeParser()
    return _time_parser
