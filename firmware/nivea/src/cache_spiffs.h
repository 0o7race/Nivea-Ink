#pragma once
#include "cache_mount.h"
#include "cache_files.h"
#include <Arduino.h>
#include <esp_partition.h>
#include <esp_spiffs.h>

namespace BridgeClient {
struct SpiffsVolume {
    static const esp_partition_t *partition() {
        // IDF 4.4.7 resolves a non-null SPIFFS label with subtype ANY internally.
        return esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "spiffs");
    }
    bool isSpiffs(const esp_partition_t &p) const { return p.subtype == ESP_PARTITION_SUBTYPE_DATA_SPIFFS; }
private:
    esp_err_t registerVolume(bool initializeBlank) const {
        esp_vfs_spiffs_conf_t config{};
        config.base_path = "/spiffs";
        config.partition_label = "spiffs";
        config.max_files = 10;
        config.format_if_mount_failed = initializeBlank;
        return esp_vfs_spiffs_register(&config);
    }
public:
    CacheMount::Attempt mount() const {
        const auto err = registerVolume(false);
        Serial.printf("[CACHE] spiffs mount: %s\n", esp_err_to_name(err));
        if (err == ESP_OK) return CacheMount::Attempt::Mounted;
        return err == ESP_FAIL ? CacheMount::Attempt::MountFailed : CacheMount::Attempt::DriverError;
    }
    bool read(const esp_partition_t *p, size_t offset, uint8_t *dst, size_t bytes) const {
        if (offset % 65536 == 0) delay(1);
        auto err = esp_partition_read(p, offset, dst, bytes);
        if (err != ESP_OK) Serial.printf("[CACHE] spiffs read offset=%u: %s\n", unsigned(offset), esp_err_to_name(err));
        return err == ESP_OK;
    }
    bool initializeBlank() const {
        Serial.println("[CACHE] full blank check passed; initializing spiffs");
        // The IDF 4.4.7 standalone formatter can format an unmounted blank
        // volume twice. This gated initialization formats once and mounts it.
        const auto err = registerVolume(true);
        Serial.printf("[CACHE] spiffs format/initial mount: %s\n", esp_err_to_name(err));
        return err == ESP_OK;
    }
    bool probe() const { return CacheFiles::verifyNewVolume("/spiffs/.nivea-init"); }
    bool unmount() const {
        const auto err = esp_vfs_spiffs_unregister("spiffs");
        Serial.printf("[CACHE] spiffs unregister: %s\n", esp_err_to_name(err));
        return err == ESP_OK;
    }
};
} // namespace BridgeClient
