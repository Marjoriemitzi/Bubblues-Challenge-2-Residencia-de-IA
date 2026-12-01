#!/usr/bin/env python3
"""Demonstracao: a resposta do Communication Agent tambem em audio (TTS), no grafo.

Usa stubs no NLU e no Retrieval e o formatador sem LLM: roda sem banco e sem chave do DeepSeek.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from orchestrator import build_graph, com_audio, run
from orchestrator.communication import communication_agent
from orchestrator.stubs import stub_nlu, stub_retrieval


def main():
    graph = build_graph(stub_nlu(), stub_retrieval, com_audio(communication_agent, habilitado=True))
    state = run(graph, "Quero um café tranquilo na Asa Sul com acesso para cadeirantes", "req-demo-audio")
    print("=== RESPOSTA TEXTUAL ===")
    print(state["final_response"])
    print("\n=== SAIDA DE AUDIO ===")
    print(state["audio_output"])


if __name__ == "__main__":
    main()
