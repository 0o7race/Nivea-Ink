#pragma once
#include "pages.h"
// Main-loop only. Update the borrowed snapshot, then mark affected pages changed.
namespace Application {
ProductData &data();
}
