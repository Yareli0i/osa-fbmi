from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from osa import config
from osa.db import commands
from osa.db.base import dispose, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await dispose()


app = FastAPI(title='OSA backend', lifespan=lifespan)


@app.get('/health')
async def health():
    return {'status': 'ok', 'faculty': config.FACULTY}


@app.get('/teachers')
async def all_teachers():
    teachers = await commands.get_all_teachers()
    return {
        'faculty': config.FACULTY,
        'teachers': [
            {'id': t.id, 'full_name': t.full_name, 'type': t.type} for t in teachers
        ],
    }


@app.get('/groups')
async def all_groups():
    groups = await commands.get_all_groups()
    return {
        'faculty': config.FACULTY,
        'groups': [
            {
                'id': g.id,
                'name': g.name,
                'teachers': [
                    {'id': t.id, 'full_name': t.full_name, 'type': t.type}
                    for t in g.teachers
                ],
            }
            for g in groups
        ],
    }


@app.get('/group/{group_name}')
async def group_by_name(group_name: str):
    group = await commands.get_group_by_name(group_name)
    if group is None:
        raise HTTPException(status_code=404, detail='Group not found')
    return {
        'id': group.id,
        'name': group.name,
        'faculty': config.FACULTY,
        'teachers': [
            {'id': t.id, 'full_name': t.full_name, 'type': t.type}
            for t in group.teachers
        ],
    }


if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        'osa.backend.main:app', host=config.BACKEND_HOST, port=config.BACKEND_PORT
    )
