"""
Database management system for the DOCX to Notion indexer.

This module provides the DatabaseManager class that handles all database
operations including schema creation, file indexing, status tracking,
and progress reporting using SQLAlchemy ORM.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from ..models.data_models import FileInfo, ProcessingStatus

# Configure logging
logger = logging.getLogger(__name__)

# SQLAlchemy base class
Base = declarative_base()


class FileRecord(Base):
    """
    SQLAlchemy model for file records in the database.

    This model represents the database schema for tracking files
    and their processing status throughout the indexing workflow.
    """

    __tablename__ = "files"

    id = Column(Integer, primary_key=True, autoincrement=True)
    file_path = Column(String(500), nullable=False, unique=True)
    relative_path = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    size = Column(Integer, nullable=False)
    status = Column(
        SQLEnum(ProcessingStatus), nullable=False, default=ProcessingStatus.PENDING
    )
    created_at = Column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    processed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)

    def to_file_info(self) -> FileInfo:
        """Convert database record to FileInfo dataclass."""
        return FileInfo(
            id=self.id,
            file_path=self.file_path,
            relative_path=self.relative_path,
            file_type=self.file_type,
            size=self.size,
            status=self.status,
            created_at=self.created_at,
            processed_at=self.processed_at,
            error_message=self.error_message,
        )


class DatabaseManager:
    """
    Manages SQLite database operations for file indexing and status tracking.

    This class provides a complete interface for database operations including
    initialization, file insertion, status updates, and progress reporting.
    """

    def __init__(self, database_path: str = "indexer.db"):
        """
        Initialize the DatabaseManager with the specified database path.

        Args:
            database_path: Path to the SQLite database file
        """
        self.database_path = database_path
        self.engine = None
        self.SessionLocal = None

    def initialize_database(self) -> None:
        """
        Initialize the database connection and create tables if they don't exist.

        This method sets up the SQLAlchemy engine, creates the database schema,
        and configures the session factory for database operations.

        Raises:
            SQLAlchemyError: If database initialization fails
        """
        try:
            # Create SQLite engine with proper configuration
            self.engine = create_engine(
                f"sqlite:///{self.database_path}",
                echo=False,  # Set to True for SQL debugging
                pool_pre_ping=True,  # Verify connections before use
                connect_args={"check_same_thread": False},  # Allow multi-threading
            )

            # Create all tables
            Base.metadata.create_all(bind=self.engine)

            # Create session factory
            self.SessionLocal = sessionmaker(
                autocommit=False, autoflush=False, bind=self.engine
            )

            logger.info(f"Database initialized successfully at {self.database_path}")

        except SQLAlchemyError as e:
            logger.error(f"Failed to initialize database: {e}")
            raise

    def get_session(self) -> Session:
        """
        Get a new database session.

        Returns:
            SQLAlchemy session instance

        Raises:
            RuntimeError: If database is not initialized
        """
        if self.SessionLocal is None:
            raise RuntimeError(
                "Database not initialized. Call initialize_database() first."
            )

        return self.SessionLocal()

    def close_connection(self) -> None:
        """
        Close the database connection and clean up resources.
        """
        if self.engine:
            self.engine.dispose()
            logger.info("Database connection closed")

    def insert_files(self, files: List[FileInfo]) -> None:
        """
        Bulk insert file information into the database.

        This method efficiently inserts multiple files while handling
        duplicates and maintaining data integrity.

        Args:
            files: List of FileInfo objects to insert

        Raises:
            SQLAlchemyError: If database insertion fails
        """
        if not files:
            logger.warning("No files provided for insertion")
            return

        session = self.get_session()
        try:
            # Convert FileInfo objects to database records
            file_records = []
            for file_info in files:
                # Check if file already exists to avoid duplicates
                existing = (
                    session.query(FileRecord)
                    .filter_by(file_path=file_info.file_path)
                    .first()
                )

                if existing:
                    logger.debug(
                        f"File already exists in database: {file_info.file_path}"
                    )
                    continue

                record = FileRecord(
                    file_path=file_info.file_path,
                    relative_path=file_info.relative_path,
                    file_type=file_info.file_type,
                    size=file_info.size,
                    status=file_info.status,
                    created_at=file_info.created_at,
                    processed_at=file_info.processed_at,
                    error_message=file_info.error_message,
                )
                file_records.append(record)

            if file_records:
                session.add_all(file_records)
                session.commit()
                logger.info(
                    f"Successfully inserted {len(file_records)} files into database"
                )
            else:
                logger.info("No new files to insert")

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to insert files: {e}")
            raise
        finally:
            session.close()

    def get_next_unprocessed_file(self) -> Optional[FileInfo]:
        """
        Retrieve the next unprocessed DOCX file from the database.

        This method returns the oldest pending DOCX file to maintain
        processing order and ensure systematic document handling.

        Returns:
            FileInfo object for the next file to process, or None if no files available

        Raises:
            SQLAlchemyError: If database query fails
        """
        session = self.get_session()
        try:
            # Query for the oldest pending DOCX file
            record = (
                session.query(FileRecord)
                .filter(
                    FileRecord.status == ProcessingStatus.PENDING,
                    FileRecord.file_type == "docx",
                )
                .order_by(FileRecord.created_at.asc())
                .first()
            )

            if record:
                logger.debug(f"Found next unprocessed file: {record.file_path}")
                return record.to_file_info()
            else:
                logger.info("No unprocessed DOCX files found")
                return None

        except SQLAlchemyError as e:
            logger.error(f"Failed to get next unprocessed file: {e}")
            raise
        finally:
            session.close()

    def update_file_status(
        self,
        file_id: int,
        status: ProcessingStatus,
        error_message: Optional[str] = None,
    ) -> None:
        """
        Update the processing status of a file in the database.

        This method tracks processing progress and handles error reporting
        for individual files throughout the workflow.

        Args:
            file_id: Database ID of the file to update
            status: New processing status
            error_message: Optional error message if processing failed

        Raises:
            SQLAlchemyError: If database update fails
            ValueError: If file_id is not found
        """
        session = self.get_session()
        try:
            record = session.query(FileRecord).filter_by(id=file_id).first()

            if not record:
                raise ValueError(f"File with ID {file_id} not found in database")

            # Update status and timestamp
            record.status = status
            record.error_message = error_message

            # Set processed_at timestamp for completed or failed status
            if status in [ProcessingStatus.COMPLETED, ProcessingStatus.FAILED]:
                record.processed_at = datetime.now(timezone.utc)

            session.commit()
            logger.debug(f"Updated file {file_id} status to {status.value}")

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to update file status: {e}")
            raise
        finally:
            session.close()

    def get_processing_summary(self) -> Dict[str, Any]:
        """
        Generate a summary of processing progress and statistics.

        This method provides comprehensive statistics about the current
        state of file processing for progress reporting and monitoring.

        Returns:
            Dictionary containing processing statistics and counts

        Raises:
            SQLAlchemyError: If database query fails
        """
        session = self.get_session()
        try:
            # Count files by status
            status_counts = {}
            for status in ProcessingStatus:
                count = session.query(FileRecord).filter_by(status=status).count()
                status_counts[status.value] = count

            # Count DOCX files specifically
            docx_total = session.query(FileRecord).filter_by(file_type="docx").count()
            docx_completed = (
                session.query(FileRecord)
                .filter(
                    FileRecord.file_type == "docx",
                    FileRecord.status == ProcessingStatus.COMPLETED,
                )
                .count()
            )
            docx_failed = (
                session.query(FileRecord)
                .filter(
                    FileRecord.file_type == "docx",
                    FileRecord.status == ProcessingStatus.FAILED,
                )
                .count()
            )
            docx_pending = (
                session.query(FileRecord)
                .filter(
                    FileRecord.file_type == "docx",
                    FileRecord.status == ProcessingStatus.PENDING,
                )
                .count()
            )

            # Calculate total files
            total_files = session.query(FileRecord).count()

            summary = {
                "total_files": total_files,
                "docx_files": {
                    "total": docx_total,
                    "completed": docx_completed,
                    "failed": docx_failed,
                    "pending": docx_pending,
                    "completion_rate": (docx_completed / docx_total * 100)
                    if docx_total > 0
                    else 0,
                },
                "status_breakdown": status_counts,
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

            logger.debug("Generated processing summary")
            return summary

        except SQLAlchemyError as e:
            logger.error(f"Failed to generate processing summary: {e}")
            raise
        finally:
            session.close()

    def get_files_by_status(self, status: ProcessingStatus) -> List[FileInfo]:
        """
        Retrieve all files with a specific processing status.

        Args:
            status: Processing status to filter by

        Returns:
            List of FileInfo objects matching the status

        Raises:
            SQLAlchemyError: If database query fails
        """
        session = self.get_session()
        try:
            records = session.query(FileRecord).filter_by(status=status).all()
            return [record.to_file_info() for record in records]

        except SQLAlchemyError as e:
            logger.error(f"Failed to get files by status {status}: {e}")
            raise
        finally:
            session.close()

    def reset_processing_status(self) -> None:
        """
        Reset all processing and failed files back to pending status.

        This method is useful for restarting the processing workflow
        or recovering from interrupted processing sessions.

        Raises:
            SQLAlchemyError: If database update fails
        """
        session = self.get_session()
        try:
            # Reset processing and failed files to pending
            updated_count = (
                session.query(FileRecord)
                .filter(
                    FileRecord.status.in_(
                        [ProcessingStatus.PROCESSING, ProcessingStatus.FAILED]
                    )
                )
                .update(
                    {
                        FileRecord.status: ProcessingStatus.PENDING,
                        FileRecord.processed_at: None,
                        FileRecord.error_message: None,
                    }
                )
            )

            session.commit()
            logger.info(f"Reset {updated_count} files to pending status")

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to reset processing status: {e}")
            raise
        finally:
            session.close()
