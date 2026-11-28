from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from invoice_agent.extraction.nodes.finish import finish_node
from invoice_agent.extraction.nodes.normalise import normalise_node
from invoice_agent.extraction.nodes.read import make_read_node
from invoice_agent.extraction.nodes.repair import make_repair_node
from invoice_agent.extraction.nodes.validate import validate_node
from invoice_agent.extraction.routing import after_read, after_validate
from invoice_agent.extraction.state import PipelineState
from invoice_agent.llm.reader import DocumentReader


def build_graph(reader: DocumentReader) -> CompiledStateGraph[PipelineState]:
    graph = StateGraph(PipelineState)
    graph.add_node("read", make_read_node(reader))
    graph.add_node("normalise", normalise_node)
    graph.add_node("validate", validate_node)
    graph.add_node("repair", make_repair_node(reader))
    graph.add_node("finish", finish_node)

    graph.add_edge(START, "read")
    graph.add_conditional_edges("read", after_read, {"normalise": "normalise", "stop": END})
    graph.add_conditional_edges("repair", after_read, {"normalise": "normalise", "stop": END})
    graph.add_edge("normalise", "validate")
    graph.add_conditional_edges("validate", after_validate, ["repair", "finish"])
    graph.add_edge("finish", END)
    return graph.compile()
