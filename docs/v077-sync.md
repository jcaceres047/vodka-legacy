# Vodka 0.7.7 synchronization candidate (Legacy 0.8.9)

Legacy 0.8.9 is the 0.8.8 candidate (tree `afb2758358de1e55bb12284484bfd3d0a811c8c9`, `tools/prepare-vodka075.py`) synchronized with stock Vodka 0.7.7 (`6a4f304a73eb96a7ba3504a956ec93f4d6527614`). The result tree is `14070556bc63d97bc046904b2374c3045dec7d4e` (1466 files). `tools/prepare-vodka077.py` rebuilds the 0.8.8 candidate and applies `tools/vodka075_candidate/sync077.patch.gz.*` (4 parts of 2 MiB). Each step is checked against a pinned tree.

## Method

The 0.8.8 candidate tree was committed on top of Vodka 0.7.6 (`0f331e0`), the base it was synchronized to. Vodka 0.7.7 was then merged three-way, so only the 0.7.6→0.7.7 delta was merged: 50 commits, 264 files, about +174k/−7k lines, including roughly 14 MB of upstream translation digest tables. 49 files conflicted. `sync077.patch` is the full diff of that merge against the 0.8.8 candidate, including the 0.8.9 version bump.

## Kept from Legacy where both sides diverged

- **Barriers (needed for RDNA1 and Pascal).** In 0.7.7, `Batch::record` called `list.Barrier()` (Enhanced Barriers) directly instead of going through `record()`, which is where adapters without Enhanced Barriers are sent to `legacy::record` (`ResourceBarrier`). Every recording now goes through `record_prefixed()`. It covers the legacy path (with 0.7.7's texture prefix emitted before the globals), async-compute sanitization, and the ordered path. Every `.Barrier(` call added in 0.7.7 was audited, and these two were the only ones.
- **Frame generation and upscalers.** `dlssfg.rs`, `xefg.rs`, `dlss.rs` and `xess.rs` are Legacy's: MVFG, DittoSR, XeSS FG on AMD, and Legacy's epochs. `xefg::reserves_latency()` was added for 0.7.7's `reflex.rs`. Upstream's frame-generation pacing (#2918) and its `framewarp` timing are left unused.
- **Shader cache.** `shader_cache.rs` is Legacy's, because Legacy keeps VSH6, an identity that includes the NoMesh flags, and scoped mesh translations. It adds `body_digest`, `abi_digest` and a no-op `finish_canaries` for 0.7.7's `translate digests`/`prepare` callers. Upstream's verified stock-shader profiles do not apply to Legacy. `pipeline/manifest.rs` is also Legacy's, with 0.7.7's runtime-only switches added.
- **Vendor policy (`vendor.rs`, new in 0.7.7).** Copy-before-tile ordering stays on for every adapter. The upstream lint `only_vendor_module_selects_host_policy` is ignored, because Legacy keeps vendor checks in its NoMesh, FSR/DittoSR and MVFG modules. Device setup still publishes `set_amd_no_mesh`, the barycentric emulation, the pixel waterfall policy and the min/max wave range after `vendor::init`.
- **Emulated mesh path.** It now uses 0.7.7's per-stage `LeanStages`, all or nothing for the emulated mesh pipeline. Replaced stages may still fall back to their translation (Legacy's rule).
- **Memory.** Legacy's `heaps::trim_idle` replaces `trim_idle_card_spare` in 0.7.7's idle sweep. Shadow slabs stay off under 8 GB, and `release_empty_under_pressure()` is built on the redesigned owned slabs. Alias-pool pruning (`poolheap::prune_layouts`) is built on upstream's `State::prune`. The tuning for the number of pipeline workers held is Legacy's.
- **Descriptor snapshots.** Legacy reads every guarded entry while a stage has byte views, and does not narrow the read by `slot_bits`.
- **Diagnostics.** Legacy's DRED report (snapshots of queued lists, bounded reads) is kept. 0.7.7's `failure_details`/`signal_result` are used for the rest.

## Taken from 0.7.7

- Loop-exit folding: upstream's `plan_latches` replaces the earlier cool_fox port. The emulated-mesh loop limit is kept.
- Async command-list closing, the slab redesign (`ownedslab`), the alias-pool lifecycle (`pool_at`), the heap pass and settle (`settle_before_close`), and sparse pressure timeouts.
- Secondary mip bias: upstream's `level_bias`. `LARP_SECONDARY_LOD_BIAS` is replaced by `LARP_SECONDARY_MIP_BIAS`.

## Validation

- `cargo test -p larp-shader --lib`: 358 passed.
- `cargo test -p larp-gpu --lib`: 1667 passed, 58 ignored. Three tests that already failed on the 0.8.8 candidate were updated to Legacy's behavior: the worker tuning in `pipeline::make` (two tests) and the standing descriptor snapshot in `draw`.
- `legacy_cache_compat`, `larp-formats` (102), `subrender` (28): passed.
- `cargo check` for larp, larp-gpu, larp-hle and larp-game with `--tests`, both plain and with `larp/diagnostics,larp/replay`: clean.
- The native Windows release build (`scripts/build-release.ps1`) and the CI workflow `vodka-077-sync.yml` reproduce the package.
- Real-card testing (RX 5700 / RDNA1) is still required before publishing. No release or tag is created.

## Reproduce

```powershell
git clone --branch vodka-077-sync https://github.com/jcaceres047/vodka-legacy.git
cd vodka-legacy
git init vodka-base
git -C vodka-base fetch --no-tags https://github.com/skuza-oss/vodka.git 926b76cb0a931daeb6f8bf04cd99907f4ff2f1cf:refs/heads/vodka075
git -C vodka-base fetch --no-tags https://github.com/skuza-oss/vodka.git 0f331e0875b1fec4acfb663a098a4d4bd7bc0fdc:refs/heads/vodka076
git -C vodka-base fetch --no-tags https://github.com/skuza-oss/vodka.git 6a4f304a73eb96a7ba3504a956ec93f4d6527614:refs/heads/vodka077
python tools/prepare-vodka077.py --vodka vodka-base --out vodka-candidate --ledger candidate077.json
python tools/verify-vodka071-source.py --source vodka-candidate --ledger candidate077.json --expected-tree 14070556bc63d97bc046904b2374c3045dec7d4e
```
