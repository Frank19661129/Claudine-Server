"""
Relative Time Parser - Preprocesses commands to replace relative time expressions
Converts "over X minuten" to absolute time BEFORE Claude processes it
"""

from datetime import datetime, timedelta
import re
from typing import Tuple, Optional


class RelativeTimeParser:
    """
    Preprocesses commands to convert relative time expressions to absolute times

    Examples:
    - "over 5 minuten" → "om 14:35" (if current time is 14:30)
    - "over een uur" → "om 15:30" (if current time is 14:30)
    - "over een half uur" → "om 15:00" (if current time is 14:30)
    """

    # Patterns for relative time expressions
    PATTERNS = [
        # "over X minuten" or "over X min"
        (r'over\s+(\d+)\s+(?:minuten|min)', 'minutes'),
        # "over X uur" or "over X uren"
        (r'over\s+(\d+)\s+(?:uur|uren)', 'hours'),
        # "over een half uur"
        (r'over\s+(?:een\s+)?half\s+uur', 'half_hour'),
        # "over een kwartier" or "over een kwartiertje"
        (r'over\s+(?:een\s+)?kwartier(?:tje)?', 'quarter_hour'),
        # "over anderhalf uur"
        (r'over\s+anderhalf\s+uur', 'hour_and_half'),
    ]

    def preprocess_command(self, command: str, current_time: Optional[datetime] = None) -> Tuple[str, bool]:
        """
        Preprocess command to replace relative time expressions with absolute times

        Args:
            command: Original command from user
            current_time: Current time (defaults to now)

        Returns:
            Tuple of (processed_command, was_modified)
        """
        if current_time is None:
            current_time = datetime.now()

        modified = False
        processed_command = command.lower()

        for pattern, time_type in self.PATTERNS:
            match = re.search(pattern, processed_command, re.IGNORECASE)
            if match:
                # Calculate the target time
                target_time = self._calculate_target_time(
                    current_time,
                    time_type,
                    match.group(1) if time_type in ['minutes', 'hours'] else None
                )

                # Replace with absolute time
                time_str = target_time.strftime("%H:%M")
                replacement = f"om {time_str}"
                processed_command = re.sub(pattern, replacement, processed_command, count=1, flags=re.IGNORECASE)
                modified = True

                print(f"[RelativeTimeParser] Replaced '{match.group(0)}' with '{replacement}'")
                break  # Only process first match

        return processed_command, modified

    def _calculate_target_time(
        self,
        current_time: datetime,
        time_type: str,
        value: Optional[str] = None
    ) -> datetime:
        """Calculate target time based on relative expression"""

        if time_type == 'minutes':
            minutes = int(value)
            return current_time + timedelta(minutes=minutes)

        elif time_type == 'hours':
            hours = int(value)
            return current_time + timedelta(hours=hours)

        elif time_type == 'half_hour':
            return current_time + timedelta(minutes=30)

        elif time_type == 'quarter_hour':
            return current_time + timedelta(minutes=15)

        elif time_type == 'hour_and_half':
            return current_time + timedelta(hours=1, minutes=30)

        else:
            return current_time


# Singleton instance
_relative_time_parser: Optional[RelativeTimeParser] = None


def get_relative_time_parser() -> RelativeTimeParser:
    """Get singleton relative time parser instance"""
    global _relative_time_parser
    if _relative_time_parser is None:
        _relative_time_parser = RelativeTimeParser()
    return _relative_time_parser
