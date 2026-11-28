extern "C" unsigned fixture_transform(unsigned value);
extern "C" unsigned fixture_counter;

extern "C" unsigned hcr2_relocation_fixture(unsigned value)
{
    return fixture_transform(value) + fixture_counter;
}
