#include "focus.h"
#include <Preferences.h>
#include <nvs.h>

namespace Focus {
namespace {
constexpr char Namespace[] = "nivea-focus";
constexpr char Key[] = "state1";
}

Read load(Record &record) {
    nvs_handle_t handle;
    const auto opened = nvs_open(Namespace, NVS_READONLY, &handle);
    if (opened == ESP_ERR_NVS_NOT_FOUND)
        return Read::Missing;
    if (opened != ESP_OK)
        return Read::Failed;
    size_t length = sizeof record;
    const auto read = nvs_get_blob(handle, Key, &record, &length);
    nvs_close(handle);
    if (read == ESP_ERR_NVS_NOT_FOUND)
        return Read::Missing;
    return read == ESP_OK && length == sizeof record ? Read::Found : Read::Failed;
}

bool save(const Record &record) {
    Preferences store;
    return store.begin(Namespace, false) && store.putBytes(Key, &record, sizeof record) == sizeof record;
}
} // namespace Focus
