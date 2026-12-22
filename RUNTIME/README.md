# Runtime v0.1 — provisional offline prototype

Python 3.10+; install RUNTIME/requirements.txt in an isolated environment.
Run from repository root:

    python -m unittest discover -s TESTS/runtime -v
    python -m RUNTIME.cli --brief "Synthetic demo" --trigger programming --output /tmp/aiqc-demo

Mock only. No network, paid API, external actions or publication. Local source hashes are not proof of current upstream state. Explicit registry trigger required; automatic intent classification, secondary routing, live adapters, real candidate judging, defect correction and domain verification remain unimplemented. Synthetic gate PASS is never a real release PASS. Do not use for production or patient data. Existing CORE and T09/T10 remain unchanged.

Local fixture test result: 11 passed; upstream full regression suite not run because direct clone was unavailable. Overall MVP acceptance: NOT PASS (partial implementation).
