# NumPy dtype, memory-sharing, and float tolerance tests

TEST_INPUTS_WRITEABLE_FALSE — Set `flags.writeable = False`; an accidental `arr += 1` then raises `ValueError`.
Wrong: leave inputs writeable. That write can corrupt a shared column later.
Check: every core test locks its input arrays.
Why: the flag guards only that handle, so the owner can still write.

NP_SHARES_MEMORY_ASSERTED_FALSE_PER_INPUT — Write `assert not np.shares_memory(result, arg)`; basic slicing and `reshape` return views.
Wrong: skip this check. A "new" result can alias its input, and a later write through either corrupts both.
Check: each function that returns an array has the assertion.

OUTPUT_DTYPE_ASSERTED_IN_EVERY_BEHAVIOUR_TEST — A `float64` array or NumPy scalar promotes a `float32` column to `float64`.
Wrong: check only the input dtype. Memory traffic can double while every value is still correct.
Check: no behaviour test checks only the input dtype.

HYPOTHESIS_FLOATS_WIDTH_32_FOR_FLOAT32 — Pass `width=32` to `st.floats`, so the generated values fit the array dtype.
Wrong: leave it out. Hypothesis generates `float64` values that `float32` cannot represent and fails the test on generation rather than on the property.
Check: every `float32` strategy in `hypothesis` sets it.

ASSERT_ALLCLOSE_ATOL_FOR_LARGE_FLOAT32_DIFFERENCES — Scale `atol` to the input magnitude; cancellation such as `(x + v) - x` near `1e5` needs it.
Wrong: use a relative tolerance alone. The test fails, and the usual reaction is to loosen `rtol` until it checks nothing.
Check: no `np.testing.assert_allclose` on such a difference has a loosened `rtol`.

CORE_TESTED_ON_EMPTY_LENGTH_1_AND_ALL_NAN — `argmax` raises on empty arrays, and `np.mean` warns and returns NaN.
Wrong: test only hand-picked examples of 3 to 10 rows. You never reach either.
Check: each core function has all three cases.
