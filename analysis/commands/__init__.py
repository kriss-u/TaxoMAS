"""Command registry — imports and wires all analysis subcommands."""

from analysis.commands import (
    appendix,
    association,
    correlate,
    group,
    network,
    pareto,
    profile,
    summary,
    taxonomy,
    validate,
    visualize,
)


def register(subparsers) -> None:
    """Register all subcommands with the top-level argument parser."""
    appendix.register(subparsers)
    association.register(subparsers)
    correlate.register(subparsers)
    group.register(subparsers)
    network.register(subparsers)
    pareto.register(subparsers)
    profile.register(subparsers)
    summary.register(subparsers)
    taxonomy.register(subparsers)
    validate.register(subparsers)
    visualize.register(subparsers)
