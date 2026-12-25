- The npm package `@xippios/config` ships the stack's shared files: a base `tsconfig.json` and the configurations of
  Prettier and ESLint. A repository lists it in its `devDependencies` by the tag of a release, and its own three files
  then point to the package. The README gives the lines, which install it with no SSH key and no token.
  (ADR-0002, https://github.com/xippios/.github/issues/213)
