"""GenOS code-serving용 데코레이터 기반 MCP 서비스.

GenOS가 이 모듈에서 ``service`` ASGI 객체를 직접 import합니다.
"""

from __future__ import annotations

import inspect
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, get_type_hints

from fastapi import Body, FastAPI
from pydantic import ConfigDict, TypeAdapter, ValidationError, validate_call


service = FastAPI(title="GenOS MCP Test Server", version="2.0.0")


def ok(data: Any) -> dict[str, Any]:
    """GenOS 성공 응답 형식."""
    return {"code": 0, "errMsg": "success", "data": data}


def fail(message: Any) -> dict[str, Any]:
    """GenOS 실패 응답 형식."""
    return {"code": 1, "errMsg": str(message), "data": None}


@dataclass(frozen=True)
class RegisteredTool:
    """등록된 도구의 메타데이터와 실행 함수."""

    name: str
    description: str
    input_schema: dict[str, Any]
    function: Callable[..., Any]


class GenOSMCP:
    """GenOS의 list/call 규격을 위한 작은 도구 레지스트리."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def tool(
        self,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """함수를 GenOS MCP 도구로 등록하는 데코레이터."""

        def decorator(function: Callable[..., Any]) -> Callable[..., Any]:
            tool_name = name or function.__name__
            if tool_name in self._tools:
                raise ValueError(f"tool already registered: {tool_name}")

            signature = inspect.signature(function)
            type_hints = get_type_hints(function)
            properties: dict[str, Any] = {}
            required: list[str] = []

            for parameter_name, parameter in signature.parameters.items():
                annotation = type_hints.get(parameter_name, Any)
                properties[parameter_name] = TypeAdapter(annotation).json_schema()

                if parameter.default is inspect.Parameter.empty:
                    required.append(parameter_name)
                else:
                    properties[parameter_name].setdefault(
                        "default", parameter.default
                    )

            input_schema: dict[str, Any] = {
                "type": "object",
                "properties": properties,
                "additionalProperties": False,
            }
            if required:
                input_schema["required"] = required

            validated_function = validate_call(
                config=ConfigDict(strict=True)
            )(function)
            self._tools[tool_name] = RegisteredTool(
                name=tool_name,
                description=(
                    description
                    or inspect.getdoc(function)
                    or f"{tool_name} 도구"
                ),
                input_schema=input_schema,
                function=validated_function,
            )
            return function

        return decorator

    def list_tools(self) -> list[dict[str, Any]]:
        """GenOS /mcp/list에 넣을 도구 정의를 반환합니다."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.input_schema,
            }
            for tool in self._tools.values()
        ]

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        """이름으로 도구를 찾아 검증된 인자로 실행합니다."""
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"unknown tool: {name}")
        return tool.function(**arguments)


mcp = GenOSMCP()


@mcp.tool()
def echo(message: str) -> str:
    """입력한 message를 그대로 돌려줍니다."""
    return f"echo: {message}"


@mcp.tool()
def now() -> str:
    """서버의 현재 시각을 ISO 8601 형식으로 반환합니다."""
    return datetime.now().astimezone().isoformat()


@mcp.tool()
def add(a: float, b: float) -> float:
    """두 숫자 a와 b를 더한 결과를 반환합니다."""
    return a + b


def result_to_text(result: Any) -> str:
    """도구 결과를 MCP text content에 넣을 문자열로 변환합니다."""
    if isinstance(result, str):
        return result
    if result is None or isinstance(result, (dict, list, tuple, bool)):
        return json.dumps(result, ensure_ascii=False, default=str)
    return str(result)


@service.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@service.post("/list", include_in_schema=False)
@service.post("/mcp/list")
def mcp_list(
    body: dict[str, Any] | None = Body(default=None),
) -> dict[str, Any]:
    # body는 현재 사용하지 않지만 GenOS 호출 형식과의 호환을 위해 받습니다.
    _ = body
    return ok({"tools": mcp.list_tools()})


@service.post("/call", include_in_schema=False)
@service.post("/mcp/call")
def mcp_call(
    body: dict[str, Any] | None = Body(default=None),
) -> dict[str, Any]:
    request = body or {}
    tool_name = request.get("name", "")
    arguments = request.get("arguments") or {}

    if not isinstance(tool_name, str) or not tool_name:
        return fail("name must be a non-empty string")
    if not isinstance(arguments, dict):
        return fail("arguments must be an object")

    try:
        result = mcp.call_tool(tool_name, arguments)
    except KeyError as error:
        return fail(error.args[0])
    except ValidationError as error:
        return fail(f"invalid arguments for {tool_name}: {error}")
    except Exception as error:
        return fail(f"tool execution failed: {error}")

    return ok(
        {
            "content": [
                {"type": "text", "text": result_to_text(result)}
            ]
        }
    )
