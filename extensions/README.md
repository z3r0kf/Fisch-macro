# Zero Client extensions

Place optional Python extension files in this folder. Each extension must expose a
register(context) function:

    def register(context):
        print("My Zero Client extension loaded")

Extensions are local code and run with your Windows user permissions. Only install
code you trust. The context is intentionally limited and does not provide a way to
send Roblox gameplay inputs.
