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
