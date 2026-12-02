{ lib, stdenv, fetchurl, makeWrapper, nodejs }:

stdenv.mkDerivation (finalAttrs: {
  pname = "productspec-parser";
  version = "0.27.0";

  src = fetchurl {
    url = "https://registry.npmjs.org/@productspec/parser/-/parser-${finalAttrs.version}.tgz";
    hash = "sha256-1ERtGybtNdDJolquO7SV2hfuFhCS/xu4VUU4it4GN1A=";
  };
  sourceRoot = "package";

  nativeBuildInputs = [ makeWrapper ];

  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/productspec-parser $out/bin
    cp -r dist package.json README.md $out/share/productspec-parser/
    makeWrapper ${nodejs}/bin/node $out/bin/productspec \
      --add-flags "$out/share/productspec-parser/dist/cli.js"
    runHook postInstall
  '';

  meta = {
    description = "Upstream ProductSpec 0.1 parser, validator and read-only CLI";
    homepage = "https://github.com/gokulrajaram/ProductSpec";
    license = lib.licenses.mit;
    platforms = lib.platforms.unix;
    mainProgram = "productspec";
  };
})
