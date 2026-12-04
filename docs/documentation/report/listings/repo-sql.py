class SqlProtocolRepository:
    def __init__(self, engine: Engine, codec: ContentCodec | None = None) -> None:
        self._engine = engine
        self._codec = codec or ContentCodec()
    # ... unit of work and the other port methods ...

    def get_version(self, version_id: str) -> ProtocolVersion:
        with self._conn() as c:
            row = c.execute(
                select(protocol_versions).where(protocol_versions.c.id == version_id)
            ).first()
            if row is None:
                raise NotFoundError(f"version {version_id}")
            return self._version(c, row)
