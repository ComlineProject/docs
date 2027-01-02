# msgpack@1



## Facts

<!-- facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Value |
| --- | --- | --- |
| `struct_fields` | How a struct's fields are written. | `by_position`: back to back, in declaration order |
| `unknown_field` | What a reader does with a field its type doesn't have. | `rejected`: refuses the value |
| `missing_optional` | What a reader does when an optional field isn't there. | `rejected`: refuses the value |
| `enum_variants` | How an enum's variant is written. | `by_name`: by its name |
| `unknown_variant` | What a reader does with a variant its type doesn't have. | `rejected`: refuses the value |
| `integer_width` | Whether an integer reads into another width. | `by_value`: any width the value fits |
| `output` | The grammar a format writes in, which an envelope's `payload` must take. | `bytes`: bytes in no grammar an envelope reads |

<!-- facts:end -->

The vectors can be found at [vectors/format-msgpack.json](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/format-msgpack.json).

