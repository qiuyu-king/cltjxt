from extensions import db


def paginate(query, page: int, limit: int):
    pagination = query.paginate(page=page, per_page=limit, error_out=False)
    return pagination.items, pagination.total


def commit():
    db.session.commit()


def rollback():
    db.session.rollback()
