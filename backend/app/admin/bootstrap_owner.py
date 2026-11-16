"""Create the first platform owner in the database configured by DATABASE_URL.

Run this once, from the backend directory, after applying all migrations. The
owner password is read interactively so it is not exposed in shell history.
"""

import argparse
from getpass import getpass

from sqlalchemy import func
from sqlalchemy.engine import make_url

from app.core.database import DATABASE_URL, SessionLocal
from app.core.security import hash_password
# Register every model and foreign-key target before SQLAlchemy configures mappers.
from app.models.coding_submission import CodingSubmission  # noqa: F401
from app.models.college import College
from app.models.college_license import CollegeLicense  # noqa: F401
from app.models.college_section import CollegeSection  # noqa: F401
from app.models.faculty_invitation import FacultyInvitation  # noqa: F401
from app.models.interview import Interview
from app.models.interview_turn import InterviewTurn  # noqa: F401
from app.models.user import User


def _database_label() -> str:
    """Describe the target database without ever printing its credentials."""
    return make_url(DATABASE_URL).render_as_string(hide_password=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Safely create the first AURA platform owner account."
    )
    parser.add_argument("email", help="Email address for the platform owner")
    parser.add_argument(
        "--name",
        required=True,
        help="Full name shown in the AURA owner dashboard",
    )
    args = parser.parse_args()
    email = args.email.strip().lower()
    full_name = args.name.strip()

    if not email or not full_name:
        parser.error("Email and name must not be empty")

    print(f"Target database: {_database_label()}")
    print("Confirm this is the intended Render production database.")
    if input('Type "CREATE OWNER" to continue: ').strip() != "CREATE OWNER":
        print("No changes made.")
        return

    password = getpass("New owner password (minimum 8 characters): ")
    password_confirmation = getpass("Confirm owner password: ")
    if len(password) < 8:
        parser.error("Password must be at least 8 characters")
    if password != password_confirmation:
        parser.error("Passwords do not match")

    db = SessionLocal()
    try:
        existing_owner = (
            db.query(User.id)
            .filter(User.is_platform_owner.is_(True))
            .first()
        )
        if existing_owner is not None:
            parser.error("A platform owner is already configured; refusing changes")

        user = (
            db.query(User)
            .filter(func.lower(User.email) == email)
            .with_for_update()
            .first()
        )
        if user is not None and not user.is_admin:
            parser.error(
                "That email already belongs to a non-admin account. "
                "Choose a dedicated owner email."
            )

        if user is None:
            college = (
                db.query(College)
                .filter(College.slug == "aura-workspace")
                .first()
            )
            if college is None:
                college = College(
                    name="AURA Workspace",
                    slug="aura-workspace",
                    is_legacy=True,
                )
                db.add(college)
                db.flush()

            user = User(
                college_id=college.id,
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
            )
            db.add(user)
        else:
            # An existing admin can be promoted without replacing their
            # credentials; this supports an intentionally pre-created account.
            user.full_name = full_name
            user.password_hash = hash_password(password)

        user.is_platform_owner = True
        user.is_admin = False
        user.is_faculty = False
        db.query(Interview).filter(
            Interview.faculty_user_id == user.id
        ).update(
            {Interview.faculty_user_id: None},
            synchronize_session=False,
        )
        db.commit()
        print(f"Platform owner account created for {email}.")
        print("Sign in through the deployed AURA app, then set the recovery code.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
