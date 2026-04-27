class ChatMemory:
    def __init__(self):
        self.store = {}

    def add(self, session_id, role, content):
        if session_id not in self.store:
            self.store[session_id] = []

        self.store[session_id].append({
            "role": role,
            "content": content
        })

    def get(self, session_id):
        return self.store.get(session_id, [])