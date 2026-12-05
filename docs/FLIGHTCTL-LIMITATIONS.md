# Flight Control 1.4.1 limitations

These tables cover MCU deployments on [Flight Control 1.4.1](https://github.com/flightctl/flightctl/tree/v1.4.1). Upstream progress was checked on 5 December 2026 against [`main` at `85feac34a`](https://github.com/flightctl/flightctl/tree/85feac34aadb448e08b1286c0ef6c71e8ff403f6).

## Upstream blockers for agent v1.0.0

| Requirement | Status on main | Deployment on 1.4.1 | Reference |
| --- | --- | --- | --- |
| Enroll with an RSA device key | PR open | Use an ECDSA device key. The RSA-only digital signature peripheral on ESP32-S3, C3 and C6 cannot be used for enrollment. [Device keys](SECURITY.md) | [PR #3940](https://github.com/flightctl/flightctl/pull/3940) |
| Revoke an enrollment certificate | Merged · fixed | The 1.4.1 API has no enrollment revocation operation. A leaked credential can submit requests until expiry. Limit its lifetime and approve devices from an allow list. [Provisioning](PROVISIONING.md#one-enrollment-certificate-per-batch) | [PR #3817](https://github.com/flightctl/flightctl/pull/3817) |
| Deploy a fleet OS image from the catalog | Merged · fixed | The fleet renderer drops the OS catalog reference. Set `os.image` directly in the fleet template. | [PR #3937](https://github.com/flightctl/flightctl/pull/3937) |

## Non-blocking for agent v1.0.0

Rows are ordered by the impact on MCU deployments, from unmitigated to mitigated.

| Limitation on 1.4.1 | Status on main | Impact and operator action | Reference |
| --- | --- | --- | --- |
| Fixed disconnect timeout | Merged · limitation remains | **Not mitigated.** After five minutes without contact the server reports `Unknown`, including for a device in scheduled sleep. | [PR #353](https://github.com/flightctl/flightctl/pull/353) |
| Withdrawn advisories remain in device and fleet findings | Merged · limitation remains | **Not mitigated.** The server inserts or updates findings returned by a scan. A finding omitted by a later scan can still count against the device, fleet and organization. | [PR #2875](https://github.com/flightctl/flightctl/pull/2875) |
| Re-enrollment after certificate expiry creates a new device record | Issue open | **Partially mitigated.** Enroll again with a valid credential, approve the new record and reapply its fleet labels. The original identity stays with the old record. | [Issue #3942](https://github.com/flightctl/flightctl/issues/3942) |
| Device class and supported app runtimes cannot be declared | Merged · limitation remains | **Partially mitigated.** Deploy WASM apps with `appType: container` and select MCUs by label. The server can still assign an unsupported workload, which the agent rejects on the device. | [PR #3645](https://github.com/flightctl/flightctl/pull/3645) |
| Device status changes trigger label reconciliation | Merged · limitation remains | **Partially mitigated.** Map only stable fields such as board and device class. This avoids label writes for volatile counters, but status changes beyond `lastSeen` can still enqueue reconciliation. | [PR #3852](https://github.com/flightctl/flightctl/pull/3852) |
| An abandoned console session can stay listed | Merged · limitation remains | **Partially mitigated.** If the operator leaves before the device joins, session cleanup can be skipped. The MCU remembers session IDs to prevent command replay and slows polling, but extra traffic continues until the entry clears. | [PR #1050](https://github.com/flightctl/flightctl/pull/1050) |
| Fleet selectors ignore `matchExpressions` | Merged · limitation remains | **Mitigated.** Use `matchLabels` for fleet ownership. An expression-only selector can leave a fleet empty. | [PR #582](https://github.com/flightctl/flightctl/pull/582) |
| A rollout batch can complete before firmware confirmation | Merged · limitation remains | **Mitigated.** The server checks the template and rendered versions. The MCU reports the new `renderedVersion` only after it confirms the running firmware. | [PR #3866](https://github.com/flightctl/flightctl/pull/3866) |
| App status has no free-form message field | Merged · limitation remains | **Mitigated.** Read the text published by `fc_set_state` from `status.systemInfo.customInfo["app.<name>"]`. | [PR #586](https://github.com/flightctl/flightctl/pull/586) |
| Republishing an OS image tag does not trigger a rollout | Merged · limitation remains | **Mitigated.** Change the fleet’s `os.image` to a new version tag or an immutable digest for each firmware release. | [PR #3453](https://github.com/flightctl/flightctl/pull/3453) |
| Inline base64 files can arrive percent-encoded | Merged · limitation remains | **Mitigated.** Provision MCU registry credentials as inline files. The MCU removes percent escapes before base64 decoding. The merged PR adds registry configuration delivery for agents that declare support. | [PR #3943](https://github.com/flightctl/flightctl/pull/3943) |
