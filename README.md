# Edge Computer Management API
This implementation fulfills the core feature (Device-to-Site assignment) and all the optional features:
1) RBAC permissions,
2) application observability,
3) weather integration.

AI usage declaration:
- definition of unit tests,
- integration with Structlog (logs), OpenTelemetry (traces) and Prometheus (metrics).


## How to run and use
1. **Build and run the image**: `docker-compose up --build`  

2. **To stop the service:** `docker-compose down`  

3. **Documentation**: visit `http://localhost:8000/docs` for the Swagger UI with complete endpoints list

4. **Observability**: visit `http://localhost:8000/metrics` for Prometheus metrics in the format of
Metric Name, optional Labels (as {key="value"}) and a Value 

5. **Usage**: three test users are created at the startup, one per role, to be able to test the application impersonating one of them.
- ADMIN role: username `admin` , password `admin123`
- IT_OPS role: username `it_ops`, password `ops123`
- ORGANIZATION_MANAGER role: username `manager`, password `mgr123`   
Use the "Authorize" section in the Swagger UI or the `/api/v1/auth/login` endpoint, providing just `username` and `password`, to get the `access_token` to include in the headers of all the API requests as `{"Authorization": "Bearer <access_token>"}`.


## Testing
The tests folder contains the unit tests which can be executed, once the container is built and started, inside the `api` service with the command:
`docker compose exec api python -m pytest`
