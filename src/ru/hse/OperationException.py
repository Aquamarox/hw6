from ru.hse.OperationResponse import OperationResponse


class OperationException(Exception):
    def __init__(self, resp: OperationResponse):
        super().__init__(resp)
        self.response = resp

    def __str__(self):
        return str(self.response)
