import 'dart:io';

import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:sqlite3/sqlite3.dart';

void main() {
  test('v1 to v2 keeps an outbox row while adding last_error_code', () async {
    final directory = await Directory.systemTemp.createTemp('makolo-migrate-');
    addTearDown(() => directory.delete(recursive: true));
    final file = File('${directory.path}/legacy.sqlite');

    final raw = sqlite3.open(file.path);
    raw.execute('''
      CREATE TABLE projection_snapshots (
        profile_id TEXT NOT NULL,
        projection_kind TEXT NOT NULL,
        resource_key TEXT NOT NULL DEFAULT '',
        schema_version INTEGER NOT NULL,
        payload_json TEXT NOT NULL,
        received_at INTEGER NOT NULL,
        source_generated_at INTEGER,
        source_updated_at INTEGER,
        last_verified_online_at INTEGER,
        fresh_until INTEGER,
        expires_at INTEGER,
        freshness_policy_id TEXT,
        PRIMARY KEY (profile_id, projection_kind, resource_key)
      );
      INSERT INTO projection_snapshots (
        profile_id, projection_kind, resource_key, schema_version,
        payload_json, received_at
      ) VALUES (
        'profile-a', 'conversation.exchange.entry', 'entry-preserved', 1,
        '{"point_id":"point-1","sequence":1}', 1
      );
      CREATE TABLE outbox_operations (
        operation_id TEXT NOT NULL PRIMARY KEY,
        profile_id TEXT NOT NULL,
        device_instance_id TEXT NOT NULL,
        operation_kind TEXT NOT NULL,
        owner TEXT NOT NULL,
        resource_kind TEXT,
        resource_id TEXT,
        payload_json TEXT NOT NULL,
        dependency_ids_json TEXT NOT NULL DEFAULT '[]',
        sequence_group TEXT,
        observed_at INTEGER NOT NULL,
        state TEXT NOT NULL DEFAULT 'queued',
        attempts INTEGER NOT NULL DEFAULT 0,
        next_retry_at INTEGER,
        intent_id TEXT NOT NULL,
        owner_idempotency_key TEXT,
        replay_policy TEXT NOT NULL
      );
      INSERT INTO outbox_operations (
        operation_id, profile_id, device_instance_id, operation_kind, owner,
        payload_json, observed_at, intent_id, replay_policy
      ) VALUES (
        'op-preserved', 'profile-a', 'device-a', 'draft.save', 'Journey',
        '{}', 1, 'intent-a', 'idempotent'
      );
      PRAGMA user_version = 1;
    ''');
    raw.close();

    final database = MakoloDatabase(NativeDatabase(file));
    addTearDown(database.close);

    final columns = await database
        .customSelect('PRAGMA table_info(outbox_operations)')
        .get();
    expect(columns.map((row) => row.data['name']), contains('last_error_code'));
    final resourceIndex = await database
        .customSelect(
          "SELECT name FROM sqlite_master "
          "WHERE type='table' AND name='resource_index'",
        )
        .get();
    expect(resourceIndex, hasLength(1));
    final rows = await database
        .customSelect('SELECT * FROM outbox_operations')
        .get();
    expect(rows.single.data['operation_id'], 'op-preserved');
    final projections = await database
        .customSelect('SELECT * FROM projection_snapshots')
        .get();
    expect(projections.single.data['resource_key'], 'entry-preserved');
    final indexes = await database
        .customSelect(
          "SELECT name FROM sqlite_master WHERE type='index' AND name IN "
          "('conversation_entry_profile_sequence','outbox_profile_state')",
        )
        .get();
    expect(
      indexes.map((row) => row.data['name']),
      unorderedEquals([
        'conversation_entry_profile_sequence',
        'outbox_profile_state',
      ]),
    );
  });
}
