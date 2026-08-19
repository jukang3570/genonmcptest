# GenOS MCP 서버

## 배포 설정

- GenOS 진입 모듈: `service.py`
- GenOS ASGI 객체: `service`
- Python 의존성: `requirements.txt`
- 헬스체크: `GET /health`
- 도구 목록: `POST /mcp/list`
- 도구 호출: `POST /mcp/call`

GenOS가 내부적으로 `from service import service`를 실행합니다. `service.py`는
`test.py`의 FastAPI `app` 객체를 `service`라는 이름으로 노출합니다.

## 등록된 도구

- `echo(message: str)`: 입력 문자열 반환
- `now()`: 서버의 현재 시각 반환
- `add(a: float, b: float)`: 두 숫자의 합 반환

## 새로운 도구 등록

`test.py`에 타입 힌트와 docstring을 가진 함수를 추가합니다.

```python
@mcp.tool()
def multiply(a: float, b: float) -> float:
    """두 숫자를 곱합니다."""
    return a * b
```

함수 이름은 도구 이름, docstring은 설명, 매개변수 타입 힌트는
`inputSchema`로 자동 변환됩니다. `/mcp/list`나 `/mcp/call`을 수정할 필요는
없습니다.

이름과 설명을 직접 지정할 수도 있습니다.

```python
@mcp.tool(name="multiply", description="두 숫자를 곱합니다.")
def multiply(a: float, b: float) -> float:
    return a * b
```

## 호출 형식

```json
{
  "name": "add",
  "arguments": {
    "a": 12,
    "b": 30
  }
}
```

응답 예시:

```json
{
  "code": 0,
  "errMsg": "success",
  "data": {
    "content": [
      {
        "type": "text",
        "text": "42.0"
      }
    ]
  }
}
```
