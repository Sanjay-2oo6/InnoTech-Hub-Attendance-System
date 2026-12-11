"""Synchronization service for offline operations."""

import logging
from datetime import datetime
from typing import Any, Dict, List
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.progress_service import add_progress

logger = logging.getLogger(__name__)


class SynchronizationService:
    """
    Coordinates offline synchronization with the backend.
    
    Responsibilities:
    - Receive synchronization requests
    - Validate synchronization payloads
    - Preserve operation order where required
    - Delegate operations to business services
    - Prevent duplicate operation processing
    - Resolve synchronization conflicts
    - Return synchronization results
    """
    
    def __init__(self, db: AsyncSession):
        """Initialize synchronization service."""
        self.db = db
        # Track processed operation IDs to prevent duplicates within a sync session
        self._processed_operations: set = set()
    
    async def process_sync(
        self,
        device_id: str,
        last_sync_at: datetime | None,
        operations: List[Dict[str, Any]],
        member_id: str
    ) -> Dict[str, Any]:
        """
        Process synchronization queue.
        
        Args:
            device_id: Unique device identifier
            last_sync_at: Timestamp of previous sync (optional)
            operations: List of offline operations to sync
            member_id: Authenticated member ID
            
        Returns:
            Synchronization result summary
            
        Raises:
            HTTPException: On validation failure or concurrent synchronization
        """
        # Validate payload
        self._validate_payload(device_id, operations)
        
        # Validate device registration and access
        # This performs implicit registration on first use and updates last_seen
        from app.services.device_service import validate_device_access
        device_uuid = UUID(device_id)
        member_uuid = UUID(member_id) if isinstance(member_id, str) else member_id
        await validate_device_access(self.db, member_uuid, device_uuid)
        
        # Prevent concurrent synchronization for the same member/device
        from app.services.sync_lock_manager import get_sync_lock_manager
        lock_manager = get_sync_lock_manager()
        
        lock_acquired = await lock_manager.acquire_sync_lock(member_uuid, device_uuid)
        if not lock_acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "SYNC_IN_PROGRESS",
                    "message": "Another synchronization is already in progress for this device."
                }
            )
        
        # Ensure lock is released even if processing fails
        try:
            # Process operations in order
            results = []
            successful = 0
            failed = 0
            
            for operation in operations:
                operation_id = operation.get("operationId")
                operation_type = operation.get("operationType")
                
                # Check for duplicate within this sync session
                if operation_id in self._processed_operations:
                    results.append({
                        "operationId": operation_id,
                        "status": "DUPLICATE",
                        "reason": "Operation already processed in this sync session."
                    })
                    continue
                
                # Check if operation was already successfully synchronized in a previous request
                is_already_synchronized = await self._is_operation_synchronized(
                    operation_id, member_uuid
                )
                
                if is_already_synchronized:
                    results.append({
                        "operationId": operation_id,
                        "status": "ALREADY_SYNCHRONIZED",
                        "reason": "Operation was already successfully synchronized in a previous request."
                    })
                    successful += 1  # Count as successful since it was previously successful
                    self._processed_operations.add(operation_id)
                    continue
                
                # Process operation
                result = await self._process_operation(operation, member_id)
                results.append(result)
                
                if result["status"] == "SUCCESS":
                    successful += 1
                    # Record successful operation for cross-request idempotency
                    await self._record_synchronized_operation(
                        operation_id, operation_type, member_uuid
                    )
                else:
                    failed += 1
                
                # Mark as processed in this session
                self._processed_operations.add(operation_id)
            
            # Build response
            return {
                "processed": len(operations),
                "successful": successful,
                "failed": failed,
                "lastSyncAt": datetime.utcnow().isoformat() + "Z",
                "results": results
            }
        finally:
            # Always release the lock, even if processing failed
            await lock_manager.release_sync_lock(member_uuid, device_uuid)
    
    def _validate_payload(
        self,
        device_id: str,
        operations: List[Dict[str, Any]]
    ) -> None:
        """
        Validate synchronization payload.
        
        Args:
            device_id: Device identifier
            operations: List of operations
            
        Raises:
            HTTPException: If payload is invalid
        """
        # Validate device ID format
        try:
            UUID(device_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": "INVALID_SYNC_PAYLOAD",
                    "message": "Device ID must be a valid UUID."
                }
            )
        
        # Validate operations list is not empty
        if not operations or len(operations) == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": "INVALID_SYNC_PAYLOAD",
                    "message": "Synchronization queue cannot be empty."
                }
            )
        
        # Validate each operation has required fields
        for idx, operation in enumerate(operations):
            if not isinstance(operation, dict):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={
                        "code": "INVALID_SYNC_PAYLOAD",
                        "message": f"Operation at index {idx} must be an object."
                    }
                )
            
            # Validate required fields
            required_fields = ["operationId", "operationType", "createdAt", "payload"]
            for field in required_fields:
                if field not in operation:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail={
                            "code": "INVALID_SYNC_PAYLOAD",
                            "message": f"Operation at index {idx} missing required field: {field}"
                        }
                    )
            
            # Validate operationId is UUID
            try:
                UUID(operation["operationId"])
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={
                        "code": "INVALID_SYNC_PAYLOAD",
                        "message": f"Operation at index {idx} has invalid operationId format."
                    }
                )
    
    async def _process_operation(
        self,
        operation: Dict[str, Any],
        member_id: str
    ) -> Dict[str, Any]:
        """
        Process a single operation by delegating to appropriate business service.
        
        Args:
            operation: Operation data
            member_id: Authenticated member ID
            
        Returns:
            Operation result with status and optional reason
        """
        operation_id = operation["operationId"]
        operation_type = operation["operationType"]
        payload = operation["payload"]
        
        try:
            # Delegate to appropriate business service based on operation type
            if operation_type == "CHECK_IN":
                await self._process_check_in(payload, member_id)
            elif operation_type == "ACTIVITY_PROGRESS":
                await self._process_activity_progress(payload, member_id)
            else:
                # Unknown operation type - skip without failing entire sync
                return {
                    "operationId": operation_id,
                    "status": "FAILED",
                    "reason": f"Unknown operation type: {operation_type}"
                }
            
            # Success
            return {
                "operationId": operation_id,
                "status": "SUCCESS"
            }
            
        except HTTPException as e:
            # Business validation failed - return specific error
            error_detail = e.detail if isinstance(e.detail, dict) else {"message": str(e.detail)}
            error_code = error_detail.get("code", "UNKNOWN_ERROR")
            error_message = error_detail.get("message", "Operation failed.")
            
            return {
                "operationId": operation_id,
                "status": "FAILED",
                "reason": error_message,
                "errorCode": error_code
            }
            
        except Exception:
            # Unexpected error: log it (it was previously swallowed silently)
            # and return a generic failure for this operation only.
            logger.exception(
                "Sync operation %s (%s) failed unexpectedly", operation_id, operation_type
            )
            return {
                "operationId": operation_id,
                "status": "FAILED",
                "reason": "An unexpected error occurred"
            }
    
    async def _process_check_in(
        self,
        payload: Dict[str, Any],
        member_id: str
    ) -> None:
        """
        Process CHECK_IN operation from offline synchronization.
        
        Validates photo reference and delegates to existing check-in business logic.
        All existing validation (session, GPS, duplicate prevention) is preserved.
        
        Args:
            payload: Check-in data including photo reference
            member_id: Authenticated member ID
            
        Raises:
            HTTPException: On validation or business rule failure
        """
        from uuid import UUID
        from app.services import attendance_service
        
        # Validate required fields
        required = ["sessionId", "latitude", "longitude", "gpsAccuracyMeters", "photoReference"]
        for field in required:
            if field not in payload:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={
                        "code": "INVALID_SYNC_PAYLOAD",
                        "message": f"CHECK_IN payload missing required field: {field}"
                    }
                )
        
        # Convert IDs
        try:
            session_id = UUID(payload["sessionId"])
            # member_id is already a string from the API - keep as string for UUID conversion
            if isinstance(member_id, UUID):
                member_uuid = member_id
            else:
                member_uuid = UUID(member_id)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": "INVALID_SYNC_PAYLOAD",
                    "message": "Invalid ID format"
                }
            )
        
        # Delegate to existing check-in service with photo reference
        # This preserves ALL existing validation:
        # - session validation
        # - session state validation  
        # - duplicate check-in prevention
        # - GPS/boundary validation
        # - photo ownership verification
        await attendance_service.check_in(
            session_id=session_id,
            member_id=member_uuid,
            lat=payload["latitude"],
            lng=payload["longitude"],
            gps_accuracy=payload["gpsAccuracyMeters"],
            photo_reference=payload["photoReference"],
            db=self.db
        )
    
    async def _process_activity_progress(
        self,
        payload: Dict[str, Any],
        member_id: str
    ) -> None:
        """
        Process activity progress operation.
        
        Args:
            payload: Progress update data
            member_id: Member ID
            
        Raises:
            HTTPException: On validation failure
        """
        from uuid import UUID
        from app.schemas.progress import ProgressCreate
        
        # Validate required fields
        required = ["assignmentId", "title", "description"]
        for field in required:
            if field not in payload:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={
                        "code": "INVALID_SYNC_PAYLOAD",
                        "message": f"Activity progress payload missing required field: {field}"
                    }
                )
        
        # Convert assignment ID to UUID
        try:
            assignment_id = UUID(payload["assignmentId"])
            # The API passes the authenticated user's id as a UUID; UUID(UUID)
            # raises AttributeError, which made every offline progress sync fail.
            member_uuid = member_id if isinstance(member_id, UUID) else UUID(member_id)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": "INVALID_SYNC_PAYLOAD",
                    "message": "Invalid ID format"
                }
            )
        
        # Create progress data
        progress_data = ProgressCreate(
            title=payload["title"],
            description=payload["description"]
        )
        
        # Delegate to progress service
        await add_progress(
            assignment_id=assignment_id,
            data=progress_data,
            member_id=member_uuid,
            db=self.db
        )
    
    async def _is_operation_synchronized(
        self,
        operation_id: str,
        member_id: UUID
    ) -> bool:
        """
        Check if an operation has already been successfully synchronized.
        
        Args:
            operation_id: Operation identifier
            member_id: Member who owns the operation
            
        Returns:
            True if operation was already synchronized, False otherwise
        """
        from sqlalchemy import select
        from app.models.synchronized_operation import SynchronizedOperation
        
        try:
            operation_uuid = UUID(operation_id)
        except (ValueError, TypeError):
            return False
        
        result = await self.db.execute(
            select(SynchronizedOperation).where(
                SynchronizedOperation.operation_id == operation_uuid,
                SynchronizedOperation.member_id == member_id
            )
        )
        
        return result.scalar_one_or_none() is not None
    
    async def _record_synchronized_operation(
        self,
        operation_id: str,
        operation_type: str,
        member_id: UUID
    ) -> None:
        """
        Record a successfully synchronized operation for idempotency tracking.
        
        Args:
            operation_id: Operation identifier
            operation_type: Type of operation
            member_id: Member who owns the operation
        """
        from app.models.synchronized_operation import SynchronizedOperation
        
        try:
            operation_uuid = UUID(operation_id)
        except (ValueError, TypeError):
            # Invalid UUID - skip recording
            return
        
        # Create synchronized operation record
        synchronized_op = SynchronizedOperation(
            member_id=member_id,
            operation_id=operation_uuid,
            operation_type=operation_type
        )
        
        self.db.add(synchronized_op)
        
        try:
            await self.db.commit()
        except Exception:
            # If commit fails (e.g., duplicate key from race condition),
            # rollback but don't fail the overall sync since the operation
            # itself succeeded
            await self.db.rollback()
