"""Integration tests for activity reports."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from httpx import AsyncClient, ASGITransport
from openpyxl import load_workbook
from io import BytesIO

from app.main import app
from app.core.database import get_db
from app.core.security import create_access_token
from app.models.activity import Activity, ActivityStatus, ActivityPriority
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence, EvidenceType
from app.models.review import Review, ReviewDecision
from app.models.user import User, UserRole


@pytest.fixture
async def override_get_db(test_db):
    """Override get_db dependency to use test database."""
    async def _override_get_db():
        yield test_db
    
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def test_activity_with_data(test_db, test_admin_user, test_member_user, override_get_db):
    """Create a test activity with assignments, progress, evidence, and reviews."""
    # Create activity
    activity = Activity(
        id=uuid4(),
        title="Test Report Activity",
        description="Activity for testing reports",
        category="Testing",
        priority=ActivityPriority.HIGH,
        status=ActivityStatus.PUBLISHED,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(activity)
    await test_db.commit()
    await test_db.refresh(activity)
    
    # Create assignment
    assignment = ActivityAssignment(
        id=uuid4(),
        activity_id=activity.id,
        user_id=test_member_user.id,
        assigned_by=test_admin_user.id,
        status=AssignmentStatus.VERIFIED,
        started_at=datetime.now(timezone.utc),
        submitted_at=datetime.now(timezone.utc),
        verified_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(assignment)
    await test_db.commit()
    await test_db.refresh(assignment)
    
    # Create progress updates
    progress1 = ProgressUpdate(
        id=uuid4(),
        assignment_id=assignment.id,
        title="First Progress Update",
        description="Initial work completed",
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(progress1)
    await test_db.commit()
    await test_db.refresh(progress1)
    
    progress2 = ProgressUpdate(
        id=uuid4(),
        assignment_id=assignment.id,
        title="Second Progress Update",
        description="More work done",
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(progress2)
    await test_db.commit()
    await test_db.refresh(progress2)
    
    # Create evidence
    evidence1 = Evidence(
        id=uuid4(),
        progress_update_id=progress1.id,
        evidence_type=EvidenceType.PHOTO,
        file_path="/media/photo1.jpg",
        file_size_bytes=1024,
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(evidence1)
    
    evidence2 = Evidence(
        id=uuid4(),
        progress_update_id=progress1.id,
        evidence_type=EvidenceType.VIDEO,
        file_path="/media/video1.mp4",
        file_size_bytes=2048,
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(evidence2)
    
    evidence3 = Evidence(
        id=uuid4(),
        progress_update_id=progress2.id,
        evidence_type=EvidenceType.PHOTO,
        file_path="/media/photo2.jpg",
        file_size_bytes=1536,
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(evidence3)
    await test_db.commit()
    
    # Create review
    review = Review(
        id=uuid4(),
        assignment_id=assignment.id,
        reviewer_id=test_admin_user.id,
        decision=ReviewDecision.VERIFIED,
        remarks="Excellent work!",
        reviewed_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(review)
    await test_db.commit()
    
    return activity, assignment


@pytest.fixture
async def admin_token(test_admin_user):
    """Create admin JWT token."""
    return create_access_token({"sub": str(test_admin_user.id)})


@pytest.fixture
async def member_token(test_member_user):
    """Create member JWT token."""
    return create_access_token({"sub": str(test_member_user.id)})


@pytest.mark.asyncio
async def test_export_activity_report_success(test_db, test_activity_with_data, admin_token, override_get_db):
    """Test exporting activity report successfully."""
    activity, assignment = test_activity_with_data
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        
        # Verify it's a valid Excel file
        wb = load_workbook(BytesIO(response.content))
        
        # Verify sheet names
        assert "Assignment Summary" in wb.sheetnames
        assert "Progress History" in wb.sheetnames
        assert "Evidence References" in wb.sheetnames
        assert "Review History" in wb.sheetnames


@pytest.mark.asyncio
async def test_export_activity_report_includes_assignments(test_db, test_activity_with_data, admin_token, override_get_db):
    """Test that activity report includes assignment data."""
    activity, assignment = test_activity_with_data
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        wb = load_workbook(BytesIO(response.content))
        ws = wb["Assignment Summary"]
        
        # Check headers
        assert ws["A1"].value == "Assignment ID"
        assert ws["B1"].value == "Member Name"
        assert ws["D1"].value == "Status"
        
        # Check data row exists
        assert ws["A2"].value is not None  # Assignment ID
        assert ws["D2"].value == "VERIFIED"  # Status


@pytest.mark.asyncio
async def test_export_activity_report_includes_progress(test_db, test_activity_with_data, admin_token, override_get_db):
    """Test that activity report includes progress history."""
    activity, assignment = test_activity_with_data
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        wb = load_workbook(BytesIO(response.content))
        ws = wb["Progress History"]
        
        # Check headers
        assert ws["C1"].value == "Progress Title"
        assert ws["D1"].value == "Description"
        
        # Check data rows (should have 2 progress updates)
        assert ws["C2"].value == "First Progress Update"
        assert ws["C3"].value == "Second Progress Update"


@pytest.mark.asyncio
async def test_export_activity_report_includes_evidence(test_db, test_activity_with_data, admin_token, override_get_db):
    """Test that activity report includes evidence references."""
    activity, assignment = test_activity_with_data
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        wb = load_workbook(BytesIO(response.content))
        ws = wb["Evidence References"]
        
        # Check headers
        assert ws["D1"].value == "Evidence Type"
        assert ws["E1"].value == "File Path"
        
        # Check data rows (should have 3 evidence items)
        assert ws["D2"].value in ["PHOTO", "VIDEO"]
        assert ws["E2"].value is not None
        assert ws["D3"].value in ["PHOTO", "VIDEO"]
        assert ws["D4"].value in ["PHOTO", "VIDEO"]


@pytest.mark.asyncio
async def test_export_activity_report_includes_reviews(test_db, test_activity_with_data, admin_token, override_get_db):
    """Test that activity report includes review history."""
    activity, assignment = test_activity_with_data
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        wb = load_workbook(BytesIO(response.content))
        ws = wb["Review History"]
        
        # Check headers
        assert ws["C1"].value == "Reviewer Name"
        assert ws["D1"].value == "Decision"
        assert ws["E1"].value == "Remarks"
        
        # Check data row
        assert ws["D2"].value == "VERIFIED"
        assert ws["E2"].value == "Excellent work!"


@pytest.mark.asyncio
async def test_export_activity_report_not_found(test_db, admin_token, override_get_db):
    """Test exporting report for non-existent activity returns 404."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{uuid4()}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_export_activity_report_member_forbidden(test_db, test_activity_with_data, member_token, override_get_db):
    """Test that members cannot export activity reports."""
    activity, assignment = test_activity_with_data
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {member_token}"}
        )
        
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_export_activity_report_by_another_admin(test_db, test_activity_with_data, override_get_db):
    """Test that any admin can export a report for any activity."""
    activity, assignment = test_activity_with_data
    
    # Create another admin user
    other_admin = User(
        id=uuid4(),
        email="otheradmin@test.com",
        full_name="Other Admin",
        role=UserRole.ADMIN,
        password_hash="hashed",
        created_at=datetime.now(timezone.utc)
    )
    test_db.add(other_admin)
    await test_db.commit()
    
    other_admin_token = create_access_token({"sub": str(other_admin.id)})
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {other_admin_token}"}
        )
        
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_export_activity_report_counts_evidence_correctly(test_db, test_activity_with_data, admin_token, override_get_db):
    """Test that evidence counts are calculated correctly."""
    activity, assignment = test_activity_with_data
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        wb = load_workbook(BytesIO(response.content))
        ws = wb["Assignment Summary"]
        
        # Check evidence count column (column J)
        assert ws["J2"].value == 3  # Total of 3 evidence items


@pytest.mark.asyncio
async def test_export_activity_report_with_no_data(test_db, test_admin_user, admin_token, override_get_db):
    """Test exporting report for activity with no assignments."""
    # Create activity with no assignments
    activity = Activity(
        id=uuid4(),
        title="Empty Activity",
        description="No assignments",
        category="Testing",
        priority=ActivityPriority.LOW,
        status=ActivityStatus.DRAFT,
        created_by=test_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    test_db.add(activity)
    await test_db.commit()
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            f"/reports/activities/{activity.id}.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        
        # Verify sheets exist but have no data rows
        wb = load_workbook(BytesIO(response.content))
        ws = wb["Assignment Summary"]
        
        # Only header row should exist
        assert ws["A1"].value == "Assignment ID"
        assert ws["A2"].value is None  # No data rows
