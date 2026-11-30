# FiftyOne Research Migration — November 29, 2026

## Confirmed migration

- FiftyOne version: 1.8.1 on Mac and EC2.
- Original Mac datasets: 31.
- Eligible Mac datasets imported: 29.
- Protected G07 datasets excluded: 2.
- Original EC2 datasets retained: 5.
- Final EC2 dataset count: 34.
- Imported Mac sample records: 18,871.
- Total consolidated sample records: 20,200.
- Known missing primary media: one historical Phase 02 test video.
- Auxiliary references repaired: 620 of 620.
- Unique auxiliary files: 612.
- Imported datasets use the prefix `mac_20261129__`.

The two G01 video identity datasets each retain 261
frame records and 330 player detections.

## Verified S3 backups

Bucket: ewnike-nhl-passing-networks-2026

### Mac datasets

Prefix: fiftyone/local_mac_backup_2026-11-29/
Archive: NHL_FiftyOne_S3_Staging_2026-11-29.tar
Bytes: 4420167680
SHA256: e70a8130c71c18aa8d2a015298d033dd16ca11d23bf9ee424ffabf51925ab710

### Original EC2 datasets

Prefix: fiftyone/ec2_premigration_backup_2026-11-29/
Archive: NHL_FiftyOne_EC2_PreMigration_2026-11-29.tar
Bytes: 87951360
SHA256: 530ace177f45b8b5a08b421242bf1170c8a2d62efb643eecddb218eef0a7f64c

### Auxiliary research files

Prefix: fiftyone/mac_auxiliary_backup_2026-11-29/
Archive: NHL_FiftyOne_Auxiliary_2026-11-29.tar
SHA256: fca60cce62b13c1f10bd5a56022f018f60e85b25eb082c0af13743561e6c99db

### Consolidated dataset metadata

Prefix: fiftyone/ec2_consolidated_metadata_2026-11-29/
Archive: NHL_FiftyOne_EC2_Consolidated_Metadata_2026-11-29.tar
Bytes: 104130560
SHA256: a946532201b565bdd60045be9c009f7ebb36bbcf262b7da97a9064a36d7026d2

## Preservation limitations

- Final export excludes media; recovery requires earlier S3 archives.
- Auxiliary file paths are specific to the current EC2 environment.
- Full restoration onto a fresh instance has not been tested.
- No EBS snapshot was identified in the earlier AWS audit.
- The full set of deployed FiftyOne plugins has not yet been audited.
- Original Mac datasets and original five EC2 datasets were retained.
- Protected G07 evaluation datasets were not migrated.

## Next research priorities

1. Verify deployed FiftyOne plugins and their dataset compatibility.
2. Inventory current puck, possession, tracking, and Re-ID outputs.
3. Assess completed versus experimental pipeline components.
4. Resume automated passing-event generation for G06.
