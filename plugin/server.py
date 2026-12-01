"""SC1MapToEngine MCP 서버 (MakerHub 플러그인 약속 contract 1, stdio).

에이전트가 '분석한 스타1 유즈맵'에 대해 묻고 답할 수 있게 합니다. 모든 도구는 무료입니다.
실행: .venv\\Scripts\\python -m plugin.server
"""
from __future__ import annotations

import asyncio
import json
import shutil
from typing import Annotated

from mcp.server.mcpserver import Context, MCPServer
from pydantic import Field

from sc1map import query as Q

from .hub import HUB_MODE, OUTPUT_DIR, Job, PluginError, log, run_job

mcp = MCPServer(
    "sc1map",
    instructions=(
        "스타크래프트1 유즈맵을 분석한 기획서에 대해 답하는 도구입니다. 모두 무료입니다.\n"
        "- 먼저 list_maps로 맵 목록을, map_overview로 맵의 큰 그림(00 기획 요약 포함)을 봅니다.\n"
        "- 구체적인 질문은 search_map(낱말 찾기) → get_trigger / get_unit / get_location / get_system으로 확인합니다.\n"
        "- 긴 설명이 필요하면 read_doc으로 문서(00 요약, 01 개요, 02 유닛, 03 업그레이드, 04 맵, 05 시스템, "
        "06 트리거 전체, 07 문구, 08 이식)를 읽습니다.\n"
        "- 답할 때 근거로 트리거 번호(T41)와 로케이션 번호(L16)를 적습니다.\n"
        "- 맵이 하나뿐이면 map을 비워도 됩니다. 처음 묻는 맵은 자동으로 분석합니다.\n"
        "- 새 게임 기획에 쓸 때는 규칙·흐름·숫자 구조만 참고하고, 스타크래프트의 이름·그림·소리와 원본 맵의 고유 문구는 쓰지 않습니다."
    ),
)

MapArg = Annotated[str, Field(description="맵 이름이나 파일 이름 일부 (맵이 하나면 비워도 됨)")]


async def _answer(ctx: Context, tool: str, fn, args: dict, call) -> object:
    """질문 하나 = 작업 하나. 답을 answer.md / answer.json으로 남기고 글로 돌려줍니다."""

    async def work(job: Job) -> dict:
        await job.progress(0, 1, "분석 결과를 찾는 중입니다")
        try:
            text, data = await asyncio.to_thread(call)
        except Q.QueryError as e:
            raise PluginError("bad_input", str(e))
        (job.dir / "answer.md").write_text(text + "\n", encoding="utf-8")
        (job.dir / "answer.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str),
                                             encoding="utf-8")
        job.files += ["answer.md", "answer.json"]
        await job.progress(1, 1, "끝났습니다")
        return {"files": ["answer.md", "answer.json"], "text": text}

    return await run_job(ctx, tool, fn, args, paid=False, work=work)


@mcp.tool(title="맵 목록", description="maps/ 폴더의 스타1 맵과 분석 상태(분석 여부, 기획 요약 작성 여부, 장르 신호)를 보여 줍니다.")
async def list_maps(ctx: Context):
    return await _answer(ctx, "list_maps", list_maps, {}, Q.list_maps)


@mcp.tool(title="맵 분석",
          description="맵을 (다시) 분석해 기획서 01~08, 배치도, MakerHub 초안, JSON을 만듭니다. "
                      "00 기획 요약은 덮어쓰지 않습니다. 결과 폴더 전체를 이 작업 폴더에도 복사합니다.")
async def analyze_map(ctx: Context, map: MapArg = ""):
    args = {"map": map}

    async def work(job: Job) -> dict:
        await job.progress(0, 3, "맵을 찾는 중입니다")
        files = Q.map_files()
        if map:
            want = Q._norm(map)
            files = [f for f in files if want in Q._norm(f.stem)]
        if not files:
            raise PluginError("bad_input", f"maps/ 폴더에서 '{map}' 맵을 찾지 못했습니다.")
        if len(files) > 1 and not map:
            raise PluginError("bad_input", "맵이 여러 개입니다: " + ", ".join(f.stem for f in files))
        await job.progress(1, 3, "맵을 분석하는 중입니다")
        out = await asyncio.to_thread(Q.analyze_file, files[0])
        await job.progress(2, 3, "결과를 복사하는 중입니다")
        dest = job.dir / out.name
        await asyncio.to_thread(shutil.copytree, out, dest, dirs_exist_ok=True)
        rel = sorted(str(p.relative_to(job.dir)).replace("\\", "/") for p in dest.rglob("*") if p.is_file())
        job.files += rel
        text, _ = await asyncio.to_thread(Q.overview, out.name)
        await job.progress(3, 3, "끝났습니다")
        return {"files": rel, "text": f"분석했습니다: {out}\n\n" + text}

    return await run_job(ctx, "analyze_map", analyze_map, args, paid=False, work=work)


@mcp.tool(title="맵 개요",
          description="맵의 큰 그림: 맵 정보, 플레이어, 승패 트리거, 장르 신호, 그리고 작성돼 있으면 00 기획 요약 전체.")
async def map_overview(ctx: Context, map: MapArg = ""):
    return await _answer(ctx, "map_overview", map_overview, {"map": map}, lambda: Q.overview(map or None))


@mcp.tool(title="맵에서 찾기",
          description="트리거(이름·설명·원문·종류), 유닛, 로케이션 역할, 기획 요약에서 낱말을 찾습니다. "
                      "띄어 쓴 낱말은 모두 들어간 것만. 예: '회복', 'Spire', '순간이동', 'Marine 생성'.")
async def search_map(
    query: Annotated[str, Field(min_length=1, description="찾을 낱말")],
    ctx: Context,
    map: MapArg = "",
    limit: Annotated[int, Field(ge=1, le=100, description="최대 결과 수")] = 20,
):
    return await _answer(ctx, "search_map", search_map, {"query": query, "map": map, "limit": limit},
                         lambda: Q.search(map or None, query, limit))


@mcp.tool(title="트리거 보기", description="트리거 하나의 실행 주체, 조건, 행동(한국어)과 원문을 보여 줍니다.")
async def get_trigger(
    index: Annotated[int, Field(ge=1, description="트리거 번호 (T41이면 41)")],
    ctx: Context,
    map: MapArg = "",
):
    return await _answer(ctx, "get_trigger", get_trigger, {"index": index, "map": map},
                         lambda: Q.trigger(map or None, index))


@mcp.tool(title="유닛 보기",
          description="유닛 능력치(체력·보호막·방어·공격·비용·생산 시간, 원작 기본값 비교), 배치 수, 생성 트리거, 관련 트리거. "
                      "원작 이름(Terran Marine)이나 맵 이름(Special Forces Marine) 일부로 찾습니다.")
async def get_unit(
    name: Annotated[str, Field(min_length=1, description="유닛 이름 일부")],
    ctx: Context,
    map: MapArg = "",
):
    return await _answer(ctx, "get_unit", get_unit, {"name": name, "map": map}, lambda: Q.unit(map or None, name))


@mcp.tool(title="로케이션 보기",
          description="로케이션(구역) 하나의 좌표, 감지 높이, 트리거에서 추정한 역할, 안에 있는 배치 유닛.")
async def get_location(
    index: Annotated[int, Field(ge=1, le=255, description="로케이션 번호 (L16이면 16, Anywhere는 64)")],
    ctx: Context,
    map: MapArg = "",
):
    return await _answer(ctx, "get_location", get_location, {"index": index, "map": map},
                         lambda: Q.location(map or None, index))


@mcp.tool(title="시스템 보기",
          description="기능별 정리. kind: victory(승리), defeat(패배), objectives(목표물), player_spawns(플레이어 유닛 지급), "
                      "enemy_spawns(적 생성·웨이브), economy(경제·보상), heal(회복), teleport(순간이동), "
                      "variables(스위치·데스 값), texts(화면 문구·브리핑), rules(규칙 강제).")
async def get_system(
    kind: Annotated[str, Field(pattern="^(" + "|".join(Q.SYSTEMS) + ")$", description="보고 싶은 시스템")],
    ctx: Context,
    map: MapArg = "",
):
    return await _answer(ctx, "get_system", get_system, {"kind": kind, "map": map},
                         lambda: Q.system(map or None, kind))


@mcp.tool(title="문서 읽기",
          description="기획서 문서 전체를 읽습니다. doc: 00(기획 요약) 01(개요) 02(유닛) 03(업그레이드) 04(맵·로케이션) "
                      "05(시스템) 06(트리거 전체, 김) 07(문구) 08(엔진 이식), 또는 MakerHub 초안 이름(유닛 표, 자원과 경제, "
                      "진영, 맵 구성, 한 줄 소개).")
async def read_doc(
    doc: Annotated[str, Field(min_length=1, description="문서 번호나 이름")],
    ctx: Context,
    map: MapArg = "",
):
    return await _answer(ctx, "read_doc", read_doc, {"doc": doc, "map": map}, lambda: Q.read_doc(map or None, doc))


def main() -> None:
    log(f"sc1map ready (hub mode: {HUB_MODE}, outputs: {OUTPUT_DIR}, maps: {Q.MAPS_DIR})")
    mcp.run("stdio")


if __name__ == "__main__":
    main()
