# Fakes, mocks, clocks, and the test database

IN_MEMORY_FAKE_PER_OWNED_PORT — A port is the interface to storage or a service; one test runs the fake and the adapter alike.
Wrong: mock each port call. The test pins the call order and breaks in a refactor.
Check: each owned port has a fake and a shared test.
Why: fakes caught 18 of 20 seeded faults against 17 for mocks. In repos with test doubles, agents used fakes in 32% and other authors in 57%.

MOCK_ONLY_WHEN_RESULT_LEAVES_PROCESS_EMAIL_PAYMENT — There the call is the behaviour, and no state can show it.
Wrong: use a mock anywhere else. It ties the test to the call order.
Check: each mock stands for such a call.

OUTSIDE_API_RESPONSE_IN_TEST_COPIED_FROM_REAL_CALL — Record one response, remove personal data, and note its date beside the fixture.
Wrong: write the response from memory. The test passes on a field name that the real API does not send, and production fails.
Check: each fake response of an outside service names the call or the API document it came from.

CLOCK_AND_RANDOM_AS_CONSTRUCTOR_PARAMETERS — Pass a fixed clock object in tests.
Wrong: domain code calls `datetime.now()`. Every test is forced into global patching.
Check: no domain code calls `datetime.now()` or `random` itself.
Why: on CPython 3.14 with 505 modules loaded, a fixed clock object cost 0.06 microseconds per test, time-machine 1.82, and freezegun 1970.

TIME_MACHINE_NOT_FREEZEGUN_FOR_GLOBAL_CLOCK — Use it when a clock cannot be injected; it works only on CPython.
Wrong: use freezegun. It patches every loaded module, so its cost grows with imports.
Check: the project does not add freezegun.
Why: time-machine 3.5.1 was about 1000 times faster per frozen test here than freezegun 1.5.5.

QUERY_TESTED_ON_PRODUCTION_DB_ENGINE_IN_ROLLED_BACK_TX — This is practitioner consensus, not measured here.
Wrong: use SQLite in place of Postgres. It hides dialect behaviour, and a fake hides the query itself.
Check: no query test runs on another engine.
