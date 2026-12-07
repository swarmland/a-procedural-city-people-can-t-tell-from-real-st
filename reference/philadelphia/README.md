# Philadelphia reference photographs

Photographs by Carol M. Highsmith, Library of Congress, Prints and Photographs Division. The Library records Highsmith's photographs as public domain in its [rights statement](https://www.loc.gov/rr/print/res/482_high.html). The five source JPEGs below are the Library's 1024-pixel derivatives. The build applies the same centered 16:9 crop and RGB normalization to each class.

| Photograph | Item record | Reproduction number | JPEG source |
| --- | --- | --- | --- |
| Brick stoop in South Philadelphia | [2019688760](https://www.loc.gov/item/2019688760/) | LC-DIG-highsm-56276 | [JPEG](https://tile.loc.gov/storage-services/service/pnp/highsm/56200/56276v.jpg) |
| Adjoining buildings in the Italian-American quarter | [2019688773](https://www.loc.gov/item/2019688773/) | LC-DIG-highsm-56289 | [JPEG](https://tile.loc.gov/storage-services/service/pnp/highsm/56200/56289v.jpg) |
| Rowhouses in Queens Village | [2019688849](https://www.loc.gov/item/2019688849/) | LC-DIG-highsm-56365 | [JPEG](https://cdn.loc.gov/service/pnp/highsm/56300/56365v.jpg) |
| South Philadelphia rowhouses and front yards | [2019689181](https://www.loc.gov/item/2019689181/) | LC-DIG-highsm-56757 | [JPEG](https://tile.loc.gov/storage-services/service/pnp/highsm/56700/56757v.jpg) |
| Landscaped South Philadelphia front yard | [2019689183](https://www.loc.gov/item/2019689183/) | LC-DIG-highsm-56759 | [JPEG](https://tile.loc.gov/storage-services/service/pnp/highsm/56700/56759v.jpg) |

The generated set uses two front-on headings, two views down the sidewalk and one oblique view across the street. It matches broad framing and housing type. Cars, foliage, lighting and facade detail remain visual differences in this first baseline.


## Verify the source files

The corpus builder checks the five archived source JPEGs against [SHA256SUMS](SHA256SUMS) before rendering. To repeat the source check manually from this directory, run `shasum -a 256 -c SHA256SUMS`. If a derivative changes, verify its item record and intended crop before updating the manifest. Changed study pixels produce a new version, which the scoring service tracks separately.
