def test_api_routers_are_registered_before_spa_fallback(client):
    from app.api import exercises, patients, server, sessions, video

    route_modules = {
        route.path: route.endpoint.__module__
        for router in (patients.router, exercises.router, sessions.router, video.router)
        for route in router.routes
    }

    assert route_modules["/patients"] == "app.api.patients"
    assert route_modules["/exercises"] == "app.api.exercises"
    assert route_modules["/session/start"] == "app.api.sessions"
    assert route_modules["/video"] == "app.api.video"

    fallback_index = next(
        index
        for index, route in enumerate(server.app.routes)
        if getattr(route, "path", None) == "/{full_path:path}"
    )
    video_index = next(
        (
            index
            for index, route in enumerate(server.app.routes)
            if getattr(route, "original_router", None) is video.router
        ),
        None,
    )
    if video_index is None:
        video_index = next(
            index
            for index, route in enumerate(server.app.routes)
            if getattr(route, "path", None) == "/video"
        )
    assert video_index < fallback_index


def test_cors_allows_the_local_development_frontend(client):
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options(
            "/patients",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "PATCH",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert "PATCH" in response.headers["access-control-allow-methods"]
        assert "Content-Type" in response.headers["access-control-allow-headers"]


def test_cors_rejects_untrusted_origins(client):
    response = client.options(
        "/patients",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_cors_rejects_unused_methods(client):
    response = client.options(
        "/patients",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PUT",
        },
    )

    assert response.status_code == 400
