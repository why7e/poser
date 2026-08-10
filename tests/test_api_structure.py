def test_api_routers_are_registered_before_spa_fallback(client):
    from app.api import server

    route_modules = {
        route.path: route.endpoint.__module__
        for route in server.app.routes
        if hasattr(route, "endpoint")
    }

    assert route_modules["/patients"] == "app.api.patients"
    assert route_modules["/exercises"] == "app.api.exercises"
    assert route_modules["/session/start"] == "app.api.sessions"
    assert route_modules["/video"] == "app.api.video"

    paths = [route.path for route in server.app.routes]
    assert paths.index("/video") < paths.index("/{full_path:path}")
