"""LangGraph StateGraph — Demand-IQ autonomous forecast management agent.

Graph topology:
    monitoring
      |-- drift=False ---> END
      |-- drift=True  ---> diagnosis
                              |
                           decision
                              |-- requires_human_review=True  ---> END
                              |                                    (item queued in human_review_queue)
                              |-- autonomous ok ----------------> training
                                                                      |
                                                                  evaluation
                                                                      |
                                                                     END

Human-in-the-loop is handled at the DecisionNode level:
  - EXTERNAL_SHOCK or DATA_QUALITY root causes always route to END after writing
    a row to human_review_queue (a PLANNER approves/rejects via the REST API).
  - Circuit breaker open also forces all traffic through human review.

The graph is compiled with MemorySaver so that a PLANNER can resume a
paused run (e.g., after approving a review queue item) by invoking the graph
with the same thread_id and human_approved=True in the state patch.
"""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from agents.nodes.decision import decision_node
from agents.nodes.diagnosis import diagnosis_node
from agents.nodes.evaluation import evaluation_node
from agents.nodes.monitoring import monitoring_node
from agents.nodes.training import training_node
from agents.state import AgentState


# ── Routing functions ─────────────────────────────────────────────────────────

def _route_after_monitoring(state: AgentState) -> str:
    """If drift detected, go to diagnosis; otherwise the run is clean — END."""
    if state.get("drift_detected"):
        return "diagnosis"
    return END


def _route_after_decision(state: AgentState) -> str:
    """Route to training if autonomous action approved; END if human review needed."""
    if state.get("requires_human_review"):
        return END
    # HALT_ALERT_DATA_QUALITY also ends the graph (no retraining)
    if state.get("recommended_action") == "HALT_ALERT_DATA_QUALITY":
        return END
    return "training"


# ── Graph construction ────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    """Construct, wire, and compile the Demand-IQ LangGraph agent."""
    graph = StateGraph(AgentState)

    # Nodes
    graph.add_node("monitoring",  monitoring_node)
    graph.add_node("diagnosis",   diagnosis_node)
    graph.add_node("decision",    decision_node)
    graph.add_node("training",    training_node)
    graph.add_node("evaluation",  evaluation_node)

    # Entry point
    graph.set_entry_point("monitoring")

    # Edges
    graph.add_conditional_edges(
        "monitoring",
        _route_after_monitoring,
        {"diagnosis": "diagnosis", END: END},
    )
    graph.add_edge("diagnosis", "decision")
    graph.add_conditional_edges(
        "decision",
        _route_after_decision,
        {"training": "training", END: END},
    )
    graph.add_edge("training", "evaluation")
    graph.add_edge("evaluation", END)

    # Compile with MemorySaver so thread state persists across resume calls
    checkpointer = MemorySaver()
    return graph.compile(checkpointer=checkpointer)


agent_graph = build_graph()


# ── Convenience runner ────────────────────────────────────────────────────────

async def run_agent(
    store_id: str,
    item_id: str,
    trigger: str = "scheduled",
    thread_id: str | None = None,
) -> AgentState:
    """Invoke the agent graph for one store/item pair.

    Args:
        store_id:  M5 store identifier, e.g. "CA_1".
        item_id:   M5 item identifier, e.g. "FOODS_1_001_CA_1".
        trigger:   "scheduled" | "manual" | "drift_alert"
        thread_id: Optional LangGraph thread identifier for MemorySaver
                   continuations.  A UUID string is generated if omitted.

    Returns:
        Final AgentState after all nodes have executed.
    """
    import uuid

    initial: AgentState = {
        "store_id": store_id,
        "item_id": item_id,
        "trigger": trigger,
        # Monitoring outputs
        "mape_current": None,
        "mape_baseline": None,
        "drift_detected": False,
        "drift_type": None,
        "psi_score": None,
        # Diagnosis outputs
        "root_cause": None,
        "diagnosis_confidence": None,
        "diagnosis_rationale": None,
        # Decision outputs
        "recommended_action": None,
        "requires_human_review": False,
        "decision_rationale": None,
        # Training outputs
        "new_model_run_id": None,
        "new_model_mape": None,
        "new_model_coverage": None,
        "training_mode": None,
        # Evaluation outputs
        "promoted": False,
        "evaluation_summary": None,
        "mape_improvement": None,
        # Cross-cutting
        "llm_tokens_used": 0,
        "error": None,
        "circuit_breaker_open": False,
        "human_review_id": None,
    }

    config = {"configurable": {"thread_id": thread_id or str(uuid.uuid4())}}
    result = await agent_graph.ainvoke(initial, config=config)
    return result
