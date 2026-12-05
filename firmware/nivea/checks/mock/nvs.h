#pragma once
#include "Preferences.h"
using nvs_handle_t = unsigned;
enum { ESP_OK, ESP_ERR_NVS_NOT_FOUND, ESP_ERR_NVS_INVALID_LENGTH, ESP_ERR_NVS_NOT_INITIALIZED };
constexpr unsigned NVS_READONLY = 1;
inline int nvs_open(const char *name, unsigned mode, nvs_handle_t *handle) {
    assert(!std::strcmp(name, "nivea-focus") && mode == NVS_READONLY);
    *handle = 1;
    return FakeNvs::openFails ? ESP_ERR_NVS_NOT_INITIALIZED :
           FakeNvs::size ? ESP_OK : ESP_ERR_NVS_NOT_FOUND;
}
inline int nvs_get_blob(nvs_handle_t handle, const char *key, void *data, size_t *length) {
    assert(handle == 1 && !std::strcmp(key, "state1"));
    if (*length < FakeNvs::size)
        return ESP_ERR_NVS_INVALID_LENGTH;
    std::memcpy(data, FakeNvs::payload, FakeNvs::size);
    *length = FakeNvs::size;
    return ESP_OK;
}
inline void nvs_close(nvs_handle_t handle) { assert(handle == 1); }
