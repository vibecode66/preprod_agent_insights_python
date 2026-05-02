"""
Cosmic Insights – Azure Function App entry point (v2 programming model).
"""

import azure.functions as func

from app.routes.analytics import bp as analytics_bp

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
app.register_blueprint(analytics_bp)