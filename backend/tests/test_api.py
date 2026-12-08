def auth(client, role="customer"):
    return client.headers_by_role[role]

def test_database_health(client):
    response=client.get("/api/health")
    assert response.status_code==200 and response.json()=={"status":"ok","database":"connected"}

def test_frontend_cors_preflight(client):
    response=client.options("/api/tickets",headers={"Origin":"http://127.0.0.1:5173","Access-Control-Request-Method":"GET","Access-Control-Request-Headers":"authorization"})
    assert response.status_code==200
    assert response.headers["access-control-allow-origin"]=="http://127.0.0.1:5173"

def test_register_login_and_no_password_hash(client):
    response=client.post("/api/auth/register",json={"full_name":"New Customer","email":"new@example.com","password":"A-strong-password-123"})
    assert response.status_code==201
    assert "hashed_password" not in response.text
    token=response.json()["access_token"]
    assert client.get("/api/auth/me",headers={"Authorization":f"Bearer {token}"}).json()["email"]=="new@example.com"
    login=client.post("/api/auth/login",json={"email":"new@example.com","password":"A-strong-password-123"})
    assert login.status_code==200
    assert "hashed_password" not in login.text

def test_registration_validation_and_duplicate(client):
    payload={"full_name":"New Customer","email":"new@example.com","password":"A-strong-password-123"}
    assert client.post("/api/auth/register",json={**payload,"password":"short"}).status_code==422
    assert client.post("/api/auth/register",json=payload).status_code==201
    assert client.post("/api/auth/register",json=payload).status_code==409

def test_invalid_login_and_jwt(client):
    assert client.post("/api/auth/login",json={"email":"customer@example.com","password":"incorrect-password"}).status_code==401
    assert client.get("/api/auth/me",headers={"Authorization":"Bearer invalid"}).status_code==401
    assert client.get("/api/auth/me").status_code==401

def test_ticket_access_filters_and_pagination(client):
    page=client.get("/api/tickets?page=1&page_size=1",headers=auth(client,"customer"))
    assert page.status_code==200 and page.json()["total"]==1 and len(page.json()["items"])==1
    assert client.get("/api/tickets",headers=auth(client,"other")).json()["total"]==1
    assert client.get("/api/tickets?priority=high",headers=auth(client,"customer")).json()["total"]==0
    assert client.get(f"/api/tickets/{client.test_ids['other_ticket']}",headers=auth(client,"customer")).status_code==404
    assert client.get(f"/api/tickets/{client.test_ids['other_ticket']}",headers=auth(client,"agent")).status_code==404

def test_customer_ticket_create_and_staff_update_permissions(client):
    created=client.post("/api/tickets",headers=auth(client),json={"subject":"My new issue","description":"Help me please","priority":"high"})
    assert created.status_code==201 and created.json()["customer_id"]==client.test_ids["customer"]
    ticket_id=created.json()["id"]
    assert client.patch(f"/api/tickets/{ticket_id}",headers=auth(client),json={"status":"resolved"}).status_code==403
    update=client.patch(f"/api/tickets/{client.test_ids['ticket']}",headers=auth(client,"agent"),json={"status":"pending","priority":"urgent"})
    assert update.status_code==200 and update.json()["status"]=="pending" and update.json()["priority"]=="urgent"
    assign=client.patch(f"/api/tickets/{client.test_ids['ticket']}",headers=auth(client,"agent"),json={"assigned_agent_id":client.test_ids["agent"],"team_id":client.test_ids["sales"]})
    assert assign.status_code==200 and assign.json()["assigned_agent"]["id"]==client.test_ids["agent"] and assign.json()["team"]["id"]==client.test_ids["sales"]
    assert client.delete(f"/api/tickets/{client.test_ids['ticket']}",headers=auth(client,"agent")).status_code==403
    assert client.delete(f"/api/tickets/{client.test_ids['ticket']}",headers=auth(client,"admin")).status_code==204

def test_staff_created_ticket_is_assigned_to_creator(client):
    response=client.post("/api/tickets",headers=auth(client,"agent"),json={"subject":"Staff opened","description":"Follow up requested","customer_id":client.test_ids["customer"]})
    assert response.status_code==201
    assert response.json()["assigned_agent_id"]==client.test_ids["agent"]
    assert client.get(f"/api/tickets/{response.json()['id']}",headers=auth(client,"agent")).status_code==200

def test_tickets_users_teams_and_assignments_are_organization_scoped(client):
    from app.database import get_db
    from app.models import Organization, Team, Ticket, TicketPriority, TicketStatus, User, UserRole
    from app.core.security import hash_password

    session_generator=client.app.dependency_overrides[get_db]()
    db=next(session_generator)
    try:
        org=Organization(id=2,name="Other workspace")
        db.add(org);db.flush()
        outsider_agent=User(full_name="Outside Agent",email="outside-agent@example.com",hashed_password=hash_password("Outside-password-123!"),role=UserRole.agent,organization_id=2)
        outsider_customer=User(full_name="Outside Customer",email="outside-customer@example.com",hashed_password=hash_password("Outside-password-123!"),role=UserRole.customer,organization_id=2)
        outsider_team=Team(name="Outside team",organization_id=2)
        db.add_all([outsider_agent,outsider_customer,outsider_team]);db.flush()
        outsider_ticket=Ticket(subject="Private",description="Other organization",customer_id=outsider_customer.id,assigned_agent_id=outsider_agent.id,team_id=outsider_team.id,organization_id=2,priority=TicketPriority.high,status=TicketStatus.open)
        db.add(outsider_ticket);db.commit()
        outsider_ticket_id=outsider_ticket.id;outsider_agent_id=outsider_agent.id;outsider_customer_id=outsider_customer.id
    finally:
        session_generator.close()

    assert client.get(f"/api/tickets/{outsider_ticket_id}",headers=auth(client,"admin")).status_code==404
    assert all(user["id"]!=outsider_agent_id for user in client.get("/api/users/agents",headers=auth(client,"admin")).json())
    assert all(user["id"]!=outsider_customer_id for user in client.get("/api/users/customers",headers=auth(client,"agent")).json())
    assert all(team["name"]!="Outside team" for team in client.get("/api/teams",headers=auth(client,"admin")).json())
    assert client.post("/api/tickets",headers=auth(client,"admin"),json={"subject":"Cross tenant","description":"Must reject","customer_id":outsider_customer_id}).status_code==422
    assert client.patch(f"/api/tickets/{client.test_ids['ticket']}",headers=auth(client,"admin"),json={"assigned_agent_id":outsider_agent_id}).status_code==422

def test_admin_user_and_team_management_and_profile_permissions(client):
    created_agent=client.post("/api/users",headers=auth(client,"admin"),json={"full_name":"New Agent","email":"new-agent@example.com","password":"New-Agent-password-123!"})
    assert created_agent.status_code==201 and created_agent.json()["role"]=="agent"
    agent_id=created_agent.json()["id"]
    assert client.get("/api/users",headers=auth(client,"customer")).status_code==403
    assert client.get(f"/api/users/{agent_id}",headers=auth(client,"customer")).status_code==403
    assert client.patch(f"/api/users/{client.test_ids['customer']}",headers=auth(client),json={"full_name":"Updated Customer"}).json()["full_name"]=="Updated Customer"
    assert client.patch(f"/api/users/{client.test_ids['customer']}",headers=auth(client),json={"is_active":False}).status_code==403
    assert client.patch(f"/api/users/{agent_id}",headers=auth(client,"admin"),json={"is_active":False}).json()["is_active"] is False
    assert client.post("/api/users",headers=auth(client,"agent"),json={"full_name":"Nope Agent","email":"nope@example.com","password":"Nope-password-123!"}).status_code==403

    team=client.post("/api/teams",headers=auth(client,"admin"),json={"name":"New Queue","description":"Tier two support"})
    assert team.status_code==201
    team_id=team.json()["id"]
    assert client.patch(f"/api/teams/{team_id}",headers=auth(client,"agent"),json={"name":"Forbidden"}).status_code==403
    assert client.patch(f"/api/teams/{team_id}",headers=auth(client,"admin"),json={"name":"Escalations"}).json()["name"]=="Escalations"
    assert client.delete(f"/api/teams/{client.test_ids['sales']}",headers=auth(client,"admin")).status_code==409
    assert client.delete(f"/api/teams/{team_id}",headers=auth(client,"admin")).status_code==204

def test_authenticated_ticket_websocket_streams_typing_and_message_events(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect
    from app.core.security import create_access_token

    ticket_id=client.test_ids["ticket"]
    with client.websocket_connect(f"/api/ws/tickets/{ticket_id}") as customer_socket:
        customer_socket.send_json({"type":"authenticate","token":client.headers_by_role["customer"]["Authorization"].removeprefix("Bearer ")})
        assert customer_socket.receive_json()["type"]=="connected"
        with client.websocket_connect(f"/api/ws/tickets/{ticket_id}") as agent_socket:
            agent_socket.send_json({"type":"authenticate","token":client.headers_by_role["agent"]["Authorization"].removeprefix("Bearer ")})
            assert agent_socket.receive_json()["type"]=="connected"
            agent_socket.send_json({"type":"typing","active":True})
            typing=customer_socket.receive_json()
            assert typing["type"]=="typing" and typing["name"]=="Agent One"
            saved=client.post(f"/api/tickets/{ticket_id}/messages",headers=client.headers_by_role["agent"],json={"message_text":"A live reply"})
            assert saved.status_code==201
            event=customer_socket.receive_json()
            assert event["type"]=="message_created" and event["ticket_id"]==ticket_id

    with client.websocket_connect(f"/api/ws/tickets/{client.test_ids['other_ticket']}") as forbidden:
        forbidden.send_json({"type":"authenticate","token":client.headers_by_role["customer"]["Authorization"].removeprefix("Bearer ")})
        with pytest.raises(WebSocketDisconnect) as closed:
            forbidden.receive_json()
        assert closed.value.code==4403

    with client.websocket_connect(f"/api/ws/tickets/{ticket_id}") as unauthenticated:
        unauthenticated.send_json({"type":"authenticate","token":create_access_token("99999")})
        with pytest.raises(WebSocketDisconnect) as closed:
            unauthenticated.receive_json()
        assert closed.value.code==4401

def test_notification_websocket_and_mark_all_read(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with client.websocket_connect("/api/ws/notifications") as socket:
        socket.send_json({"type":"authenticate","token":client.headers_by_role["agent"]["Authorization"].removeprefix("Bearer ")})
        assert socket.receive_json()["type"]=="connected"
        created=client.post("/api/tickets",headers=client.headers_by_role["customer"],json={"subject":"Need help","description":"Please review this request"})
        assert created.status_code==201
        event=socket.receive_json()
        assert event["type"]=="notification" and event["ticket_id"]==created.json()["id"]
        assert client.patch("/api/notifications/read-all",headers=client.headers_by_role["agent"]).json()["updated"]>=1
        assert client.get("/api/notifications?unread_only=true",headers=client.headers_by_role["agent"]).json()==[]

    with client.websocket_connect("/api/ws/notifications") as forbidden:
        forbidden.send_json({"type":"authenticate","token":"bad-token"})
        with pytest.raises(WebSocketDisconnect) as closed:
            forbidden.receive_json()
        assert closed.value.code==4401

def test_ticket_websocket_revokes_access_after_reassignment(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    ticket_id=client.test_ids["ticket"]
    with client.websocket_connect(f"/api/ws/tickets/{ticket_id}") as socket:
        socket.send_json({"type":"authenticate","token":client.headers_by_role["agent"]["Authorization"].removeprefix("Bearer ")})
        assert socket.receive_json()["type"]=="connected"
        response=client.patch(f"/api/tickets/{ticket_id}",headers=client.headers_by_role["admin"],json={"assigned_agent_id":None,"team_id":client.test_ids["engineering"]})
        assert response.status_code==200
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code==4403

def test_message_chronology_and_internal_note_permissions(client):
    ticket_id=client.test_ids["ticket"]
    customer_note=client.post(f"/api/tickets/{ticket_id}/messages",headers=auth(client),json={"message_text":"secret","message_type":"internal_note"})
    assert customer_note.status_code==403
    first=client.post(f"/api/tickets/{ticket_id}/messages",headers=auth(client),json={"message_text":"Customer reply"})
    reply=client.post(f"/api/tickets/{ticket_id}/messages",headers=auth(client,"agent"),json={"message_text":"Agent response"})
    note=client.post(f"/api/tickets/{ticket_id}/messages",headers=auth(client,"agent"),json={"message_text":"Private staff note","message_type":"internal_note"})
    assert [first.status_code,note.status_code,reply.status_code]==[201,201,201]
    assert note.json()["message_type"]=="internal_note"
    customer_messages=client.get(f"/api/tickets/{ticket_id}/messages",headers=auth(client))
    assert all(m["message_type"]!="internal_note" for m in customer_messages.json())
    staff_messages=client.get(f"/api/tickets/{ticket_id}/messages",headers=auth(client,"agent"))
    assert [m["message_text"] for m in staff_messages.json()]==["Customer reply","Agent response","Private staff note"]
    latest=client.get(f"/api/tickets/{ticket_id}",headers=auth(client)).json()["latest_message"]
    assert latest["message_type"]=="agent" and latest["message_text"]=="Agent response"

def test_message_ticket_access_is_enforced(client):
    response=client.get(f"/api/tickets/{client.test_ids['other_ticket']}/messages",headers=auth(client))
    assert response.status_code==404

def test_dashboard_stats_recent_and_performance(client):
    stats=client.get("/api/dashboard/stats",headers=auth(client,"admin")).json()
    assert stats=={"total":2,"open":1,"pending":1,"resolved":0,"closed":0,"urgent":0,"escalated":0,"customers":2,"active_agents":1}
    assert len(client.get("/api/dashboard/recent-tickets",headers=auth(client,"admin")).json())==2
    performance=client.get("/api/dashboard/agent-performance",headers=auth(client,"admin"))
    assert performance.status_code==200 and len(performance.json())==1
    assert client.get("/api/dashboard/agent-performance",headers=auth(client)).status_code==403

def test_notifications_are_private_and_markable(client):
    ticket_id=client.test_ids["ticket"]
    client.post(f"/api/tickets/{ticket_id}/messages",headers=auth(client,"agent"),json={"message_text":"Notification test"})
    own=client.get("/api/notifications",headers=auth(client))
    assert own.status_code==200 and len(own.json())==1
    notif_id=own.json()[0]["id"]
    assert client.patch(f"/api/notifications/{notif_id}/read",headers=auth(client,"other")).status_code==404
    assert client.patch(f"/api/notifications/{notif_id}/read",headers=auth(client)).json()["is_read"] is True

def test_widget_chat_creates_ticket_for_customer_only(client):
    response=client.post("/api/chat",headers=auth(client),json={"message":"Widget request"})
    assert response.status_code==200 and response.json()["ticket_id"]
    messages=client.get(f"/api/tickets/{response.json()['ticket_id']}/messages",headers=auth(client))
    assert messages.status_code==200 and messages.json()[0]["message_text"]=="Widget request"
    assert client.post("/api/chat",headers=auth(client,"agent"),json={"message":"Not a customer"}).status_code==403
