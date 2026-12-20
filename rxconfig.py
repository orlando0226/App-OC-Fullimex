import os
import reflex as rx

config = rx.Config(
    app_name="app_pedidos",
    api_url=os.getenv("API_URL", "http://localhost:8000"),
    state_auto_setters=True,
)
