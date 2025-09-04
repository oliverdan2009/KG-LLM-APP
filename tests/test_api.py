"""
Tests for the API endpoints.
"""

import json, os, tempfile, sys, time, pytest
import uuid
from fastapi.testclient import TestClient
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import app

@pytest.fixture
def client():
    client = TestClient(app)
    return client

# test_create_session tests the chat endpoint by creating a new session
# with a test conversation ID and verifying the response structure
def test_create_session(client):
    response = client.post('/chat', json={
        'conversation_id': 'test-conv-1',
        'message': 'Hello'
    })
    assert response.status_code == 200
    data = response.json()
    assert 'conversation_id' in data
    assert 'reply' in data

