# v0.7.4-dev.1 | ARM64 validation

This is an experimental source build. No published image, Git tag or Home Assistant installation is required for the Docker checks. Use Docker Desktop in Linux container mode with Buildx and Python 3 on the host.

## From the repository root on Gold

Run `python tools/validate_arm64.py`. The script builds both local tags, checks the architecture and version labels, imports NumPy and initializes the Solace builder. It starts each packaged entrypoint on an isolated loopback network and verifies a synthetic aircraft passes through the JSON input, then stops and removes its temporary container. Initial connection failures before the fixture starts are expected. Images are retained. The script does not access the production broker or publish ports.

The Dockerfile uses the BuildKit target platform. Build for linux/arm64 to get the aarch64 label or linux/amd64 to get amd64. A BUILD_ARCH label override alone cannot select the CPU. AMD64 keeps Alpine, Bashio and S6. ARM64 uses the glibc Solace wheel with Debian Bookworm and Tini because the pinned wheel is unavailable on ARM64 musl. Both images supply their own init, matching init=false. ARM64 limits numerical workers to one after testing under emulation. Native performance remains unmeasured.

## Optional local replay on Gold

Use a local analytical export you are authorized to replay. Keep the recording outside the repository. From PowerShell in the repository root run

```powershell
docker run --rm --platform linux/arm64 -p 127.0.0.1:18089:8085 --mount "type=bind,source=C:\Development\aircraft-analysis-history.geojson.gz,target=/history,readonly" --mount "type=bind,source=$PWD\tools\bridge_replay.py,target=/opt/bridge_replay.py,readonly" --entrypoint python3 fr24-dump1090-bridge:0.7.4-dev.1-arm64 /opt/bridge_replay.py
```

Open http://127.0.0.1:18089/ on Gold. Stop with Ctrl+C. The mounted helper replaces the startup command for this test only. It rebases recorded positions, uses synthetic IDs per segment, expires positions after 30 seconds and loops 35 seconds after the last sample. Geographic data remains real. The UI reports aircraft_json. This exercises neither live SWIM nor SBS. Map tiles may use the network. The helper and recordings are excluded from the app build.

## Before release

- Test both builds through Supervisor on separate test installations. Verify the local builder supports target-stage selection, AppArmor, ingress, health, recovery, configuration persistence, dashboard installation, Home lookup and graceful restart. Check both /status and a moving track. A green /health alone can indicate settings recovery.
- Back up app data before upgrade testing. Confirm the existing slug, settings and stored coverage and density survive a test upgrade. Avoid installing alongside the same slug on production.
- Measure native ARM64 CPU, memory, poll cadence and motion gaps during sustained operation. Check the five inputs separately. Use independent authorized SWIM queues for live tests.
- The Python suite uses a 30-second timeout only for cold airport loading. The envelope test requests the same fixed observation date for JSON and GeoJSON.
