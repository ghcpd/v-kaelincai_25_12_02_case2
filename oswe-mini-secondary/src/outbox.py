from typing import List, Dict

class Outbox:
    """In-memory transactional outbox for PoC.

    API:
      - add(message): append to outbox
      - drain(): return all messages and clear
      - peek(): get all messages without clearing
    """
    def __init__(self):
        self._store: List[Dict] = []

    def add(self, message: Dict):
        self._store.append(message)

    def drain(self) -> List[Dict]:
        batch = list(self._store)
        self._store.clear()
        return batch

    def peek(self) -> List[Dict]:
        return list(self._store)
