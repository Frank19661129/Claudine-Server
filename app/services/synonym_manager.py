"""
Synonym Manager Service
Manages user-defined calendar provider synonyms with file-based storage
"""

import json
from pathlib import Path
from typing import Optional, Dict, List
from datetime import datetime
from app.models.synonym import SynonymItem
import threading


class SynonymManager:
    """
    Manages calendar provider synonyms
    Storage: JSON file with per-user synonyms
    """

    def __init__(self, storage_path: Optional[Path] = None):
        if storage_path is None:
            storage_path = Path.home() / ".claudine" / "synonyms.json"

        self.storage_path = storage_path
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

        # Initialize storage if not exists
        if not self.storage_path.exists():
            self._save_data({})

    def _load_data(self) -> Dict[str, Dict[str, dict]]:
        """Load all synonym data from disk"""
        try:
            with self._lock:
                if not self.storage_path.exists():
                    return {}

                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Error loading synonyms: {e}")
            return {}

    def _save_data(self, data: Dict[str, Dict[str, dict]]):
        """Save all synonym data to disk"""
        try:
            with self._lock:
                with open(self.storage_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving synonyms: {e}")

    def learn_synonym(
        self,
        synonym: str,
        target: str,
        user_id: str = "default"
    ) -> tuple[bool, Optional[SynonymItem], Optional[str]]:
        """
        Learn a new synonym for a calendar provider

        Args:
            synonym: The synonym text (e.g., 'MO', 'werk')
            target: Target provider(s): 'o365', 'google', 'both', 'all'
            user_id: User identifier

        Returns:
            (success, synonym_item, error_message)
        """
        synonym_lower = synonym.lower().strip()
        target_lower = target.lower().strip()

        # Validate target
        valid_targets = ['o365', 'google', 'both', 'all', 'outlook', 'gmail', 'madano']
        if target_lower not in valid_targets:
            return False, None, f"Invalid target: {target}. Must be one of: {', '.join(valid_targets)}"

        # Normalize target
        target_normalized = {
            'outlook': 'o365',
            'gmail': 'google',
            'madano': 'both',
            'all': 'both',
        }.get(target_lower, target_lower)

        # Load existing data
        data = self._load_data()

        if user_id not in data:
            data[user_id] = {}

        now = datetime.now().isoformat()

        # Check if updating existing
        is_update = synonym_lower in data[user_id]

        # Store synonym
        data[user_id][synonym_lower] = {
            "synonym": synonym_lower,
            "target": target_normalized,
            "user_id": user_id,
            "created_at": data[user_id][synonym_lower]["created_at"] if is_update else now,
            "updated_at": now
        }

        self._save_data(data)

        synonym_item = SynonymItem(**data[user_id][synonym_lower])
        return True, synonym_item, None

    def delete_synonym(
        self,
        synonym: str,
        user_id: str = "default"
    ) -> tuple[bool, Optional[str]]:
        """
        Delete a synonym

        Args:
            synonym: The synonym to delete
            user_id: User identifier

        Returns:
            (success, error_message)
        """
        synonym_lower = synonym.lower().strip()

        # Load existing data
        data = self._load_data()

        if user_id not in data or synonym_lower not in data[user_id]:
            return False, f"Synonym '{synonym}' does not exist"

        # Delete synonym
        del data[user_id][synonym_lower]

        # Clean up empty user entries
        if not data[user_id]:
            del data[user_id]

        self._save_data(data)
        return True, None

    def get_synonym(
        self,
        synonym: str,
        user_id: str = "default"
    ) -> Optional[SynonymItem]:
        """Get a specific synonym"""
        synonym_lower = synonym.lower().strip()
        data = self._load_data()

        if user_id in data and synonym_lower in data[user_id]:
            return SynonymItem(**data[user_id][synonym_lower])

        return None

    def exists(
        self,
        synonym: str,
        user_id: str = "default"
    ) -> bool:
        """Check if a synonym exists"""
        return self.get_synonym(synonym, user_id) is not None

    def list_synonyms(
        self,
        user_id: str = "default"
    ) -> List[SynonymItem]:
        """List all synonyms for a user"""
        data = self._load_data()

        if user_id not in data:
            return []

        return [SynonymItem(**item) for item in data[user_id].values()]

    def resolve_synonym(
        self,
        synonym: str,
        user_id: str = "default"
    ) -> Optional[str]:
        """
        Resolve a synonym to its target provider

        Args:
            synonym: The synonym to resolve
            user_id: User identifier

        Returns:
            Target provider or None if not found
        """
        item = self.get_synonym(synonym, user_id)
        return item.target if item else None


# Singleton instance
_synonym_manager: Optional[SynonymManager] = None


def get_synonym_manager() -> SynonymManager:
    """Get singleton synonym manager instance"""
    global _synonym_manager
    if _synonym_manager is None:
        _synonym_manager = SynonymManager()
    return _synonym_manager
