        repo = SqlProtocolRepository(engine, codec)
        users = SqlUserDirectory(engine)
        registry = default_registry()  # "none", "nearest_pump_step", "nearest_step"
        chain = CheckChain()  # mandatory UnitCheck and LimitCheck; no hospital checks in v1
        gate = AvailabilityGate(repo, clock, settings.default_fallback)
