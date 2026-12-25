"""Session visibility must preserve explicit empty component selections."""

from typing import Literal

import pytest

from fastmcp import Client, FastMCP
from fastmcp.server.context import Context


@pytest.mark.parametrize("selector", ["names", "keys", "tags"])
@pytest.mark.parametrize("selection", ["empty", "matching", "nonmatching", "omitted"])
@pytest.mark.parametrize("enabled", [True, False])
async def test_session_selection_matches_global_selection(
    selector: Literal["names", "keys", "tags"],
    selection: Literal["empty", "matching", "nonmatching", "omitted"],
    enabled: bool,
) -> None:
    server = FastMCP("Selection")
    names: set[str] | None = {"report"} if selector == "tags" else None
    keys: set[str] | None = None
    tags: set[str] | None = None if selector == "tags" else {"finance"}
    if selection != "omitted":
        if selector == "tags":
            tag = "finance" if selection == "matching" else "other"
            tags = set() if selection == "empty" else {tag}
        else:
            name = "report" if selection == "matching" else "other"
            value = name if selector == "names" else f"tool:{name}@"
            selected = set() if selection == "empty" else {value}
            if selector == "names":
                names = selected
            else:
                keys = selected

    @server.tool(tags={"finance"})
    def report() -> str:
        return "report"

    @server.tool
    async def update_visibility(ctx: Context) -> list[str]:
        if enabled:
            await ctx.enable_components(tags=tags, names=names, keys=keys)
        else:
            await ctx.disable_components(tags=tags, names=names, keys=keys)
        return sorted(tool.name for tool in await ctx.fastmcp.list_tools())

    if enabled:
        server.disable(tags={"finance"})
        server.enable(tags=tags, names=names, keys=keys)
    else:
        server.disable(tags=tags, names=names, keys=keys)

    async with Client(server) as client:
        expected = sorted(tool.name for tool in await client.list_tools())
        result = await client.call_tool("update_visibility")

    assert result.data == expected
    should_match = selection in {"matching", "omitted"}
    assert ("report" in result.data) is (enabled if should_match else not enabled)


@pytest.mark.parametrize("enabled", [True, False])
async def test_empty_tags_with_components_filter_matches_nothing(
    enabled: bool,
) -> None:
    """Regression test for #7836: tags=set() with components={'tool'} matches nothing."""
    server = FastMCP("EmptyTags")

    @server.tool(tags={"admin"})
    def delete_all() -> str:
        return "deleted"

    @server.tool(tags={"public"})
    async def configure(ctx: Context) -> None:
        if enabled:
            await ctx.enable_components(tags=set(), components={"tool"})
        else:
            await ctx.disable_components(tags=set(), components={"tool"})

    if enabled:
        server.disable(tags={"admin"}, components={"tool"})

    async with Client(server) as client:
        before = [t.name for t in await client.list_tools()]
        await client.call_tool("configure", {})
        after = [t.name for t in await client.list_tools()]

    expected = ["configure"] if enabled else ["configure", "delete_all"]
    assert sorted(before) == expected
    assert sorted(after) == expected
