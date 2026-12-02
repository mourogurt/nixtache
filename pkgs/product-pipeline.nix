{ python3Packages }:

python3Packages.buildPythonApplication {
  pname = "product-pipeline";
  version = "0.1.0";
  pyproject = true;
  src = ../tools/product-pipeline;
  build-system = [ python3Packages.setuptools ];

  postInstall = ''
    skills="$out/${python3Packages.python.sitePackages}/skills"
    mkdir -p "$skills"
    cp -r skills/* "$skills/"
  '';

  meta = {
    description = "Repository-neutral ProductSpec, OpenSpec and Beads lifecycle orchestration";
    mainProgram = "product-pipeline";
  };
}
