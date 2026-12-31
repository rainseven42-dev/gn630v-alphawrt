# AlphaWRT GN630V — factory MAC recovery candidate

AlphaWRT by [idiazraz](https://github.com/idiazraz/gn630v-alphawrt). This is a source-patch candidate for that GPL-2.0 project, not a separate firmware or a flashable image. Related: [issue #39](https://github.com/idiazraz/gn630v-alphawrt/issues/39) and [PR #40](https://github.com/idiazraz/gn630v-alphawrt/pull/40).

## Hardware evidence (two GN630V units, AlphaWRT 0.7.4)

- The U-Boot environment window at `0x7c000` (16 KiB) contains syntactically valid and distinct `ethaddr` values on both units, read from the read-only bootloader MTD. The exact values and private fingerprints are omitted. Both units passed the read-only CRC32 check.
- On both units, the fixed 17-byte value at `0x7c34e` does not match `ethaddr`; the current `eth0` MAC also differs from the factory value.
- Both have `eth0/addr_assign_type = 1` (random). The satellite's eth0 MAC changed after reboot; both units' corresponding Wi-Fi PHY MACs are identical, and persisted on satellite across reboot.
- The satellite reconnected wirelessly after reboot with mesh state `ok`, uplink `bhsta`, no new duplicate-source warning in the supplied report, and one temporary startup disconnect with three 4addr errors. The original manual MAC override resolved the field incident; it is not proof this proposed firmware patch works.

## Source review and patch scope

AlphaWRT build.sh pins OpenWrt base `40dae2d99323675511c85f2830b36133158cf448` and kernel base `fcecadf4175c4cf6b98b93d613755402fafefdb5` from Sirherobrine23. The DTS points to an absolute MAC cell at offset `0x7c34e`; the Ethernet driver falls back to `eth_hw_addr_random()` if MAC retrieval fails except probe defer. The existing U-Boot env parser can locate named variables and verify CRC32, but does not support a nonzero environment offset inside the NVMEM provider. The EN7523 kernel config already enables `CONFIG_NVMEM_LAYOUT_U_BOOT_ENV=y` in the pinned source.

1. `kernel-patches/0038-nvmem-allow-uboot-env-offset.patch`: add optional `env-offset` binding, bound the env window within its NVMEM provider, read only the window, preserve CRC verification, and register cell offsets relative to the original provider (including quoted MAC handling). Offset defaults to zero for existing consumers.
2. `patches/0028-airoha-gn630v-resolve-factory-ethaddr.patch`: replace the fixed MAC cell with the named `ethaddr` in a `u-boot,env` layout at `0x7c000`, size `0x4000`. Preserve all existing MTD partition definitions/order, read-only bootloader flag and MAC consumer offsets.

The DTS already assigns base factory MAC +0 to Ethernet, +1 to PON, and +4 to Wi-Fi. **Do not merge the current PR #40 BSSID derivation unchanged:** eth0 +1 is both unstable with random eth0 and overlaps the intended PON address once the base is restored. A separate mesh patch should use a persistent, per-device, domain-separated locally administered unicast BSSID, preserve existing validated overrides when safe, and check for collisions (including across nodes). This bundle does not implement an untested new allocation policy or change mesh synchronization, PON configuration, boot flags or flash contents.

## Validation performed in the workspace

Full build remains blocked: the local host lacked required packages; the Docker Cloud Sandbox dependency request returned HTTP 403 under its restricted egress policy. No flashable candidate image has been produced. See [wireless mesh field report](GN630V-WIRELESS-MESH-RECOVERY.md).

- Both patches applied with `git apply --check` and `git am` to the exact fetched source files at the pinned base commits in isolated repositories. `git diff --check` passed. Subsequent validation applied the complete OpenWrt rebase and both full patch series at the pinned revisions successfully.
- `test_env_model.py` verifies two synthetic CRC-valid images with different variable positions; absolute offsets; invalid bounds; bad CRC rejection; and execution of the read-only CRC AWK diagnostic on synthetic bytes. These tests are an independent model, not execution of patched kernel C.
- `sh -n verify-env-crc.sh` passed.

## Required checks before a firmware build or flash

1. Run the read-only CRC32 validation separately on both live units (root SSH), using available BusyBox tools. The bundled synthetic-test script uses host `od`, which was not present on the tested router; do not assume that it runs unchanged on the router. It reads the documented 16 KiB window and prints only CRC status. No raw bytes, keys or MACs are printed. Both already passed in the field report; repeat on additional hardware and require a valid CRC; if not, stop and verify exact vendor environment format and region. Do not send an environment dump publicly.
2. Review with the maintainer, apply both patches to a fresh branch of the AlphaWRT project, reconcile numbering if upstream advanced, and validate the full rebase and patch series. Run kernel compilation, dtbs and dt-schema checks. The generic binding change needs maintainer review and regression tests for offset-zero layouts.
3. Test a recovery-safe RAM boot on a spare/test GN630V supported variant before considering an image install. Follow AlphaWRT's official install and recovery docs. The original stock bank and MTD numbering must remain intact. Do not flash this ZIP.
4. Confirm both units' factory `ethaddr` is valid, distinct, and equals the new eth0 address, and that the eth0 address is stable over multiple reboots. Verify NVMEM probe and CRC logs, PHY and VAP identity, no duplicate MACs among all device interfaces or routers, DHCP, wired and wireless connectivity, PON behavior where applicable, fresh wireless mesh pairing/reset, roaming/synchronization and sustained operation. Verify both bank boot paths on appropriate test hardware.
5. Revisit PR #40 only after factory identity is fixed and validated. Check the existing mesh registration identity migration because old random IDs may have been stored by the controller.

References:
- DTS: https://github.com/Sirherobrine23/openwrt/blob/40dae2d99323675511c85f2830b36133158cf448/target/linux/airoha/dts/en7523-skyworth_gn630v.dts
- Ethernet fallback: https://github.com/Sirherobrine23/airoha_kernel/blob/fcecadf4175c4cf6b98b93d613755402fafefdb5/drivers/net/ethernet/airoha/airoha_eth.c#L140-L156
- Existing parser: https://github.com/Sirherobrine23/airoha_kernel/blob/fcecadf4175c4cf6b98b93d613755402fafefdb5/drivers/nvmem/layouts/u-boot-env.c
- Recovery: https://github.com/idiazraz/gn630v-alphawrt/blob/main/docs/RECOVERY.md

Status: candidate only. Source-only candidate. No completed firmware build, no hardware flashing, and no claims of hardware validation of this patch.

Hardware update, 2027-01-01: both 16 KiB U-Boot environment CRC32 checks passed on the main and satellite GN630V using the replacement hexdump/AWK read-only diagnostic. This verifies the environment window, not the new firmware. No full patched firmware build or test has been completed.

Local pre-build update: the complete OpenWrt rebase and patch series and complete pinned kernel base-kernel and kernel-patches series both applied successfully. Both final source diffs passed git diff --check. OpenWrt make prereq failed for missing ncurses, rsync and GNU awk on the current build host; no image was produced. No device-tree schema check or hardware boot test has been performed.
