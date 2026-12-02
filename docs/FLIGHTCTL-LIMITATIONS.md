# Flight Control: limitations found

These findings were recorded against Flight Control 1.4.0. The blocker table also covers 1.4.1. Upstream status was verified on 2 December 2026 against [`main` at `fb98fa501`](https://github.com/flightctl/flightctl/tree/fb98fa501a690d246a6139df745350d32bf12256) and open upstream issues and pull requests.

---

## Upstream blockers for agent v1.0.0

Flight Control 1.4.1 lacks all three fixes. RSA enrollment is the only one still awaiting merge into `main`. [Changes from 1.4.0 to 1.4.1](https://github.com/flightctl/flightctl/compare/v1.4.0...v1.4.1)

| Requirement | Status on `main` | Target Flight Control release | Upstream |
| --- | --- | --- | --- |
| 1. Revoke an enrollment certificate | Merged | 1.5 | [PR #3817](https://github.com/flightctl/flightctl/pull/3817) |
| 2. Enroll with an RSA device key | Pending merge | Unconfirmed | [PR #3940](https://github.com/flightctl/flightctl/pull/3940) |
| 3. Deploy a fleet OS image from the catalog | Merged | 1.5 | [PR #3937](https://github.com/flightctl/flightctl/pull/3937) |

On `main`, revoking an enrollment credential disables the approval policies bound to it. An administrator can dismiss the revocation flag on an individual device with `flightctl override device/NAME --reason …`. The server records the decision and continues to reject new enrollments with that credential. [Policy disablement](https://github.com/flightctl/flightctl/pull/3980) · [Device override](https://github.com/flightctl/flightctl/pull/3972)

An `EnrollmentApprovalPolicy` retains the certificate signing request (CSR) for its enrollment credential. An operator who tries to delete a CSR bound to a policy receives HTTP 409. [Enrollment approval policies](https://github.com/flightctl/flightctl/pull/3927)

---

## Non-blocking for agent v1.0.0

| # | Limitation | Upstream status | Upstream |
| --- | --- | --- | --- |
| 4 | [Re-enrollment after certificate expiry creates a new device record](#4-re-enrollment-after-certificate-expiry-creates-a-new-device-record) | On `main`, the server can approve a new enrollment and assign fleet labels when exactly one enabled policy passes all checks. After expiry the MCU still gets a new identity. Issue #3942 tracks recovery of the original record. | [Automatic approval](https://github.com/flightctl/flightctl/pull/4000) · [Maintainer response on #3942](https://github.com/flightctl/flightctl/issues/3942#issuecomment-7043342015) |
| 5 | [Fixed 5-minute disconnect timeout (`DeviceDisconnectedTimeout`)](#5-fixed-5-minute-disconnect-timeout-devicedisconnectedtimeout) | The API now accepts one-time update windows. The server still uses a single disconnect timeout for every device, including one scheduled to sleep. | [One-time update windows](https://github.com/flightctl/flightctl/pull/3889) · [Timeout definition](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/api/core/v1beta1/consts.go#L54) |
| 6 | [`matchExpressions` in the fleet selector is accepted but ignored](#6-matchexpressions-in-the-fleet-selector-is-accepted-but-ignored) | The API accepts `matchExpressions` from PR #582. Fleet ownership on `main` still reads only `matchLabels`. | [PR #582](https://github.com/flightctl/flightctl/pull/582) · [Fleet matching code](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/internal/tasks/fleet_selector.go#L589-L615) |
| 7 | [Batch success can precede firmware confirmation](#7-batch-success-can-precede-firmware-confirmation) | The Linux agent can report the terminal rollback outcome in `status.updateContext`. The server still excludes devices with desired `spec.firmware` or an outstanding firmware attempt from the batch success count. For MCU rollouts via `spec.os.image`, success still depends on when the device reports `renderedVersion`. | [Rollback outcomes](https://github.com/flightctl/flightctl/pull/3971) · [Batch completion query](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/internal/store/device/store.go#L1526-L1557) |
| 8 | [No way to declare the device class or the supported runtimes](#8-no-way-to-declare-the-device-class-or-the-supported-runtimes) | A nonempty rendered `configResources` list now requires explicit `status.systemInfo.configResourcesSupported: true`. An empty list needs no capability report. The API still lacks a field for supported application runtimes. | [Configuration capability](https://github.com/flightctl/flightctl/pull/3920) · [Proposed shared capability check](https://github.com/flightctl/flightctl/pull/4012) · [Proposed one-time schedule check](https://github.com/flightctl/flightctl/pull/3936) |
| 9 | [No free-form status field per app](#9-no-free-form-status-field-per-app) | The upstream per-app schema still has no message field. | [Application status schema](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/api/core/v1beta1/openapi.yaml#L8512-L8563) |
| 10 | [The server compares `os.image` only as a string](#10-the-server-compares-osimage-only-as-a-string) | Upstream records observed runtime digests for delta updates. The renderer still copies a directly configured `os.image` into the spec, so republishing that tag alone does not trigger a fleet rollout. | [PR #3782](https://github.com/flightctl/flightctl/pull/3782) · [OS image rendering](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/internal/tasks/device_render.go#L530-L539) |
| 11 | [A change in the status is a label event](#11-a-change-in-the-status-is-a-label-event) | Label mappings now use a shared CEL expression evaluator. The server skips reconciliation when only `lastSeen` changes. Changes to other status fields can still enqueue reconciliation even when the mapped labels keep the same values. | [Shared CEL evaluator](https://github.com/flightctl/flightctl/pull/3922) · [Reconciliation trigger](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/internal/service/common/device.go#L364-L369) |
| 12 | [An inline file given in base64 reaches the device percent-encoded](#12-an-inline-file-given-in-base64-reaches-the-device-percent-encoded) | The server encrypts rendered `configResources` at rest and can deliver them to the agent. Using OCI repositories with `devicePullAccess` to generate registry resources for workload and OS images is still under review. The inline file renderer continues to preserve percent escapes. | [Encrypted delivery](https://github.com/flightctl/flightctl/pull/3912) · [Proposed registry renderer](https://github.com/flightctl/flightctl/pull/3943) · [Inline file rendering](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/internal/tasks/device_render.go#L1278-L1293) |
| 13 | [A withdrawn advisory stays on the devices](#13-a-withdrawn-advisory-stays-on-the-devices) | The upstream sync still skips empty scan results and upserts the findings returned for each digest. It has no removal step for a finding omitted from a later scan. | [Trustify scanner refactor](https://github.com/flightctl/flightctl/pull/3437) · [Scan reconciliation](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/internal/tasks/vulnerability_sync.go#L122-L147) |
| 14 | [A console session whose user left before the device came stays listed](#14-a-console-session-whose-user-left-before-the-device-came-stays-listed) | The device-console handler still returns HTTP 504 before session cleanup when the device misses the join deadline. Open PRs add journal retrieval and a dedicated log-streaming endpoint. | [Console timeout](https://github.com/flightctl/flightctl/blob/fb98fa501a690d246a6139df745350d32bf12256/internal/transport/v1beta1/console.go#L60-L87) · [Journal retrieval](https://github.com/flightctl/flightctl/pull/3946) · [Log-streaming endpoint](https://github.com/flightctl/flightctl/pull/3990) |

Each section below gives the impact and what the agent or the operator does today.

### 4. Re-enrollment after certificate expiry creates a new device record

If the management certificate expires while the device is offline, its original name, labels and fleet association stay with the old record. With a valid enrollment credential, the MCU agent generates a new key and requests enrollment under a new name. Once enrollment is approved, the operator can apply the labels needed for fleet selection to the new record. On upstream `main`, an approval policy can supply these labels on the new record. Open PR #4001 proposes an operator override for a manually rejected enrollment request. PR #3950 clarifies renewal timing while a management certificate is still valid. [Manual enrollment decisions](https://github.com/flightctl/flightctl/pull/4001) · [Renewal timing](https://github.com/flightctl/flightctl/pull/3950)

For deployments behind a TLS-terminating proxy, open issue #4011 requests support for forwarding a verified device client certificate. It concerns authentication of a device with a valid certificate. [Trusted proxy proposal](https://github.com/flightctl/flightctl/issues/4011)

### 5. Fixed 5-minute disconnect timeout (`DeviceDisconnectedTimeout`)

Flight Control marks a device as `Unknown` after five minutes without contact, even when a battery-powered device is sleeping until its next scheduled check-in. For normally connected devices, operators use the five-minute timeout to detect a missed check-in. Fleet-scheduled sleep is planned for v2.0. [Roadmap](ROADMAP.md#v200-planned)

### 6. `matchExpressions` in the fleet selector is accepted but ignored

The fleet controller ignores `matchExpressions`. A selector using only expressions can leave a fleet empty without informing the operator (`internal/tasks/fleet_selector.go`). The supplied fleet definitions use `matchLabels`. For example, the ESP-IDF fleet selects devices labeled `site=lab` and `os=esp-idf`. Exact label matches let operators target the intended devices and roll out a fleet spec. [Fleet definition](../tools/fleet/idf-lab.yaml)

### 7. Batch success can precede firmware confirmation

Flight Control counts a device as successful when its template and rendered versions match the rollout. If the device reports the new `renderedVersion` at download time, the next batch can start before the first device confirms a working image. The agent keeps reporting the previous version while the new firmware is awaiting confirmation. It reports the new version only after confirmation. Open PR #3924 would reject stale, versioned status reports. PR #3999 would preserve the rollback explanation in `status.updated.info`. [Status report ordering](https://github.com/flightctl/flightctl/pull/3924) · [Rollback failure details](https://github.com/flightctl/flightctl/pull/3999)

### 8. No way to declare the device class or the supported runtimes

Flight Control lets operators assign `compose`, `quadlet` or `helm` workloads to an MCU. It also accepts Podman fields such as ports and volumes that the MCU cannot use. Operators deploy WASM images with `appType: container`. The agent checks the app type on the device and reports an error for unsupported types. Open PR #4012 would retain the last successful render and exclude incompatible devices from rollout capacity until they report the required capability. The proposal covers rendered content such as `configResources`. [MCU apps](APPS.md)

### 9. No free-form status field per app

An operator looking at the standard per-app status can see the lifecycle state, but `DeviceApplicationStatus` has no message field for an app reading such as `calibrating`. The agent publishes the text supplied by `fc_set_state` under `status.systemInfo.customInfo["app.<name>"]`, keyed by app name. Operators can already read each app's message alongside the device status. [App state reporting](APPS.md#where-the-data-goes)

### 10. The server compares `os.image` only as a string

Publishing different firmware under the same tag leaves `os.image` unchanged. Devices can keep running the old firmware even though the registry now serves a new image for that tag. Operators change the fleet's `os.image` for each release, using a new version tag or pinning the new digest (`@sha256:…`). A changed reference triggers the normal firmware rollout. Open PR #3933 would let a fleet omit its OS image when a template condition is false. Detecting a changed digest behind a directly configured tag remains open. [Conditional OS images](https://github.com/flightctl/flightctl/pull/3933)

### 11. A change in the status is a label event

The default `custom-info` mapping turns changing heap, uptime and traffic counters into label writes. Flight Control also requests label reconciliation whenever status changes beyond `lastSeen` (`deviceStatusesEqual` in `internal/service/common/device.go`).

The supplied mapping copies stable fields such as board and device class. Operators can select devices with `custominfo.flightctl.io/deviceClass=zephyr` and must preserve managed labels when editing a device to avoid HTTP 409. The agent updates the `Updating` timestamp only when the condition changes and samples counters at startup, after five minutes and then hourly. Fleet selection and app state reporting still work. [Fleet label mapping](../tools/fleet/labelsync-custom-info.yaml) · [Measured reconciliation events](METRICS.md#management-traffic)

### 12. An inline file given in base64 reaches the device percent-encoded

An inline base64 file such as registry credentials can arrive with percent escapes. For example, `aGk=` arrives as `aGk%3D`. The Linux agent's base64 decoder rejects `%` according to its source. File delivery was tested on the MCU agent.

The MCU agent removes the escapes before base64 decoding. The provisioning tools supply plain text, which Flight Control encodes correctly. Both input forms deliver usable files on the MCU. Open PR #3969 would install registry credentials per execution account on the Linux agent. Issue #1192 separately requests reuse of the device certificate for registry authentication. [Per-account registry credentials](https://github.com/flightctl/flightctl/pull/3969) · [Device certificate for registry access](https://github.com/flightctl/flightctl/issues/1192) · [MCU registry configuration](REGISTRY.md#fleet-configuration)

### 13. A withdrawn advisory stays on the devices

A withdrawn advisory can still count against a device, its fleet and the organization. Flight Control's `UpsertFindings` inserts and updates findings but leaves entries that Trustify has removed. The agent reports the running image digest. It cannot clear a server finding. The reported digest identifies the running release and its SBOM, and matching advisories reach the fleet view. [Advisory test](SBOM.md#what-was-verified-with-a-test-advisory)

### 14. A console session whose user left before the device came stays listed

If the user leaves before the device joins (after 60 s for a CLI timeout or 50 s in the UI's Logs tab), the stale session keeps the server answering spec requests immediately. This increases management traffic.

The agent remembers the last 64 sessions it opened across restarts, closes an unjoined session after one minute and switches from 5-second to 15-second polling after only remembered sessions have been listed for a minute. Operators can still open a new console session, and a remembered session cannot replay its command. Extra polling continues until the stale entry clears. [Console behavior](CONSOLE.md#how-it-works)
