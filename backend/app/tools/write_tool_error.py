class WriteToolError(Exception):
    """Raised when a write tool is called; routed to ApprovalRequest."""

    def __init__(self, action_type: str, payload: dict):
        self.action_type = action_type
        self.payload = payload
        super().__init__(f"Approval required for: {action_type}")
