class ProviderError(Exception):
    """응답 제공자에서 발생한 오류. 화면에 보여줄 한국어 메시지와 HTTP 상태 코드를 가집니다.
    (OpenAI 원문 오류 메시지는 키 일부가 포함될 수 있어 그대로 노출하지 않습니다.)"""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
