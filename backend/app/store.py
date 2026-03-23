from __future__ import annotations

from threading import Lock
from typing import Dict

from .models import FunctionNode, TesterNode


class InMemoryStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self.function_nodes: Dict[str, FunctionNode] = {}
        self.tester_nodes: Dict[str, TesterNode] = {}

    def add_function_node(self, node: FunctionNode) -> None:
        with self._lock:
            self.function_nodes[node.id] = node

    def add_tester_node(self, node: TesterNode) -> None:
        with self._lock:
            self.tester_nodes[node.id] = node

    def delete_node(self, node_id: str) -> bool:
        with self._lock:
            if node_id in self.function_nodes:
                del self.function_nodes[node_id]
                # delete attached testers
                for tid in list(self.tester_nodes.keys()):
                    if self.tester_nodes[tid].target_node_id == node_id:
                        del self.tester_nodes[tid]
                return True
            if node_id in self.tester_nodes:
                del self.tester_nodes[node_id]
                return True
            return False


store = InMemoryStore()