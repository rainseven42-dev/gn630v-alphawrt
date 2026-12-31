# AlphaWRT GN630V wireless mesh: duplicate backhaul MAC recovery

Field test: 31 December 2026. AlphaWRT by [idiazraz](https://github.com/idiazraz/gn630v-alphawrt).

Related: [issue #39](https://github.com/idiazraz/gn630v-alphawrt/issues/39) and [PR #40](https://github.com/idiazraz/gn630v-alphawrt/pull/40).

## Environment and reproduction

- Two Skyworth GN630V units, AlphaWRT 0.7.4 (r39687+73-dad8b7a101).
- One main router connected to the ISP ONU, one satellite in AP/mesh mode with a wireless uplink.
- The reported reproduction sequence is to reset an already-flashed AlphaWRT unit to its defaults (not revert to stock firmware), switch the satellite to mesh mode, and pair wirelessly with no Ethernet backhaul: select Add Device on the main router's mesh page and use the satellite's WPS button.
- Observe repeated disconnects or a flapping mesh state after pairing. The saved field notes do not record a fresh factory-reset reproduction carried out after the recovery.

This is AlphaWRT's wireless backhaul case, not a test of interoperability with generic 802.11s devices.

## Diagnosis

The satellite repeatedly logged:

```text
br-lan: received packet on bhsta with own address as source address
```

SSH diagnostics showed that the satellite's backhaul AP interface (`bh0`) had the same MAC address as the parent BSSID to which its 5 GHz backhaul station (`bhsta`) was connected. The kernel treated incoming parent traffic as having a local bridge-port source address. The warning alone is not conclusive; check the addresses.

On the satellite, inspect:

```sh
uptime
iw dev bhsta link
ip -br link
cat /tmp/alphawrt-mesh-ap.json
logread | grep 'own address as source' | tail -20
```

Compare the `Connected to` BSSID with the MAC of `bh0`. Keep the raw output private until device addresses and any secrets have been redacted.

The upstream `package/alphawrt-mesh/root/usr/share/alphawrt/mesh.uc` defines `bh0` in `bh_bss()` as UCI section `wireless.alphawrt_bh` and `bhsta` separately in `bh_sta()`. The inspected main-branch implementation does not set a `macaddr` in `bh_bss()`.

## Bug in the original AlphaWRT firmware (before the fix)

The original firmware in this report means AlphaWRT 0.7.4 before the workaround, not the manufacturer's stock Skyworth firmware. No stock-firmware diagnosis was performed.

1. During wireless pairing, the satellite joins the main router through `bhsta` on the 5 GHz radio and also exposes a backhaul AP (`bh0`) on that radio.
2. The original `bh_bss()` configures the AP's SSID, encryption, WDS, hidden and multi-AP options, but leaves its MAC address unspecified. Therefore no explicitly unique BSSID is enforced by the mesh configuration.
3. On the affected hardware, once the station was associated, the actual `bh0` MAC matched the remote parent's BSSID. Issue #39 attributes that to hostapd's default MAC handling on the mt7915 driver when both interfaces share the PHY; the observed equality is verified in field notes, but the low-level driver mechanism has not been independently isolated.
4. Because both interfaces participate in `br-lan`, the bridge sees traffic sourced from its own local port address arriving through `bhsta`. The duplicate-address warning and unstable uplink follow. WPS is the pairing trigger, not evidence of a faulty WPS button.
5. Explicitly assigning a distinct BSSID via UCI removes the observed conflict. The upstream `ensure()` helper only sets/deletes options named in its input map; it does not erase extra UCI keys. Committing wireless configuration makes the override persistent across a normal reboot, which matches the recorded test. A reset of AlphaWRT configuration is different from a reboot and can remove the manual override.

The open firmware patch attempts to allocate the BSSID automatically at creation instead of asking users to repair it manually. It must still be validated for uniqueness, especially if device base MACs overlap adjacent addresses or a radio has a related MAC. The present field evidence does not justify declaring the proposed allocation universally safe.

## Previously tested manual workaround

Use a verified wired recovery connection to the satellite before editing or reloading wireless. Establish recovery access separately from wireless-only pairing. Record the current network-adapter settings and restore them after recovery.

Back up the original wireless configuration before changing it; it may contain Wi-Fi credentials. The original field recovery stored a root-only copy at `/etc/mesh-recovery/wireless-before-mac-fix`. If creating a backup on a different device, do not overwrite an existing recovery copy.

Set a unique, locally administered unicast MAC for the satellite's backhaul AP. Check that it does not conflict with another interface or node. The exact MAC used on the tested unit is intentionally omitted from this public guide.

```sh
# Replace the placeholder with a verified unique MAC before executing.
uci set wireless.alphawrt_bh.macaddr='<unique-satellite-backhaul-MAC>'
uci commit wireless
wifi reload
```

The placeholder is not a literal valid MAC. Do not reuse the same MAC across satellites. Reloading wireless interrupts connectivity.

## Observed results

| Check | After workaround, cable disconnected | After one satellite reboot |
| --- | --- | --- |
| Mesh state | `ok` | `ok` |
| Uplink | `bhsta` | `bhsta` |
| Signal | Approximately -52 dBm | Approximately -53 dBm |
| Ping results | 30/30 successful | 10/10 successful |
| Assigned MAC | Applied | Persisted |
| Duplicate-source warnings | Recovery observed | No new warnings recorded since reboot |

These are the original field-test results, not a new live test performed while writing this document. One reboot and short ping runs do not establish long-term stability. The reported `synced: false` state was not investigated; configuration synchronization remains unverified.

## Rollback

The backup contains sensitive wireless settings. Restoring it overwrites wireless changes made since the backup and may reintroduce the MAC collision. Verify wired management access, the backup's identity and integrity, and preserve the current configuration first.

The original recorded recovery used:

```sh
umask 077
cp /etc/config/wireless /etc/mesh-recovery/wireless-before-restore
cp /etc/mesh-recovery/wireless-before-mac-fix /etc/config/wireless
wifi reload
```

Use these paths only if they correspond to the verified backup on your device.

## Proposed firmware change and outstanding verification

PR #40 proposes assigning an explicit `macaddr` in `bh_bss()` using `box_id()` (eth0) with the last octet incremented, and adds a test that the main backhaul MAC is present and differs from eth0. The manual UCI workaround above is the change demonstrated on real hardware. The proposed automatic derivation is not established as collision-free across devices or verified here on a rebuilt firmware image.

The maintainer requested a comparison of both units' Wi-Fi PHY addresses and eth0 addresses before and after rebooting one unit:

```sh
cat /sys/class/ieee80211/*/macaddress
cat /sys/class/net/eth0/address
```

### Maintainer-requested follow-up — 1 January 2027

Both units were compared, and the satellite was observed before and after a reboot. The corresponding Wi-Fi PHY addresses matched across both devices; the satellite's Wi-Fi PHY addresses remained unchanged after reboot. Its `eth0` address changed. The satellite reconnected to the main router over wireless `bhsta` (signal -49 dBm in the subsequent SSH link snapshot). PHY link rates are not throughput measurements. The anonymized satellite report showed mesh state `ok`, no LAN carrier, and no new duplicate-source warning in that snapshot; it also showed a temporary startup disconnect and three 4addr errors followed by reconnection. Long-term stability and synchronization have not been established.

A separate read-only check compared the factory `ethaddr` variable against the fixed DTS location and current Ethernet MAC:

| Check | Main | Satellite |
| --- | --- | --- |
| U-Boot env window at 0x7c000 | 16384 bytes | 16384 bytes |
| U-Boot env CRC32 (little-endian stored CRC, calculated over remaining bytes) | PASS | PASS |
| Factory ethaddr syntax | Valid | Valid |
| Factory ethaddr across units | Distinct | Distinct |
| Fixed DTS offset 0x7c34e vs factory ethaddr | Mismatch | Mismatch |
| eth0 vs factory ethaddr | Mismatch | Mismatch |
| eth0 addr_assign_type | 1 (random) | 1 (random) |

Both live CRC tests used a read-only MTD read, BusyBox hexdump and AWK. No raw MAC, fingerprint or environment contents are published.

### Source-level factory MAC diagnosis and PR caution

- The [pinned GN630V DTS](https://github.com/Sirherobrine23/openwrt/blob/40dae2d99323675511c85f2830b36133158cf448/target/linux/airoha/dts/en7523-skyworth_gn630v.dts#L156-L175) uses a hardcoded ASCII MAC location of 0x7c34e. The [pinned Airoha Ethernet driver](https://github.com/Sirherobrine23/airoha_kernel/blob/fcecadf4175c4cf6b98b93d613755402fafefdb5/drivers/net/ethernet/airoha/airoha_eth.c#L140-L156) falls back to a random address when MAC lookup fails (except probe deferral). The live results strongly support this failure path; kernel instrumentation or a rebuilt image is still needed to verify causation on the devices.
- [AlphaWRT's Wi-Fi initialization patch](https://github.com/idiazraz/gn630v-alphawrt/blob/v0.7.4/patches/0001-airoha-trusted-firmware-a-not-by-default-for-the-Sky.patch#L134-L168) expects the factory Ethernet address and sets per-band UCI MAC overrides once. Existing devices may retain stale overrides derived from random eth0. No evidence was found that per-boot eth0 randomization is intentional.
- The DTS allocates the factory MAC +1 to PON, so PR #40's current eth0 +1 backhaul derivation is not safe to merge unchanged. Once factory MAC recovery works, that derivation could collide with PON. The manual distinct, locally administered MAC workaround remains the only hardware-demonstrated mesh correction.
- The proposed source fix uses CRC-checked named ethaddr lookup in the U-Boot environment, without changing the read-only bootloader partition layout. The candidate generic parser offset change and DTS patch applied successfully to the full pinned OpenWrt rebase and kernel patch series; independent synthetic model tests passed. Kernel compilation, device-tree validation and hardware testing remain outstanding. A separate stable mesh BSSID allocation policy and migration of existing overrides require review.

The CRC results validate environment integrity on both tested devices, not the unbuilt firmware patch, and do not establish that the manufacturer's stock firmware is affected.

Further hardware validation should cover fresh wireless pairing, satellite reboot and reconnection, address uniqueness across nodes and interfaces, and configuration synchronization. No GPON or firmware source changes are made by this documentation.
