{ pkgs ? import <nixpkgs> { } }:
pkgs.python3Packages.buildPythonApplication {
  pname = "sona-quiz";
  version = "1.0";
  format = "other";
  src = pkgs.lib.cleanSourceWith {
    src = ./.;
    filter = p: _: !(builtins.elem (baseNameOf p) [ "mobile" ".git" "result" "__pycache__" ]);
  };
  nativeBuildInputs = [ (pkgs.wrapGAppsHook3 or pkgs.wrapGAppsHook) pkgs.gobject-introspection ];
  buildInputs = [ pkgs.gtk3 pkgs.at-spi2-core pkgs.gsettings-desktop-schemas ]
    ++ (with pkgs.gst_all_1; [ gstreamer gst-plugins-base gst-plugins-good gst-libav ]);
  propagatedBuildInputs = [ pkgs.python3Packages.pygobject3 ];
  dontBuild = true;
  dontWrapGApps = true;
  doCheck = true;
  checkPhase = "python3 test_quiz.py";
  installPhase = ''
    install -Dm755 sona_quiz.py $out/bin/sona-quiz
    install -Dm644 -t $out/share/sona-quiz quiz_core.py songs.json LICENSE
    install -Dm644 sona-quiz.desktop $out/share/applications/sona-quiz.desktop
  '';
  preFixup = ''
    makeWrapperArgs+=("''${gappsWrapperArgs[@]}" --set SONA_QUIZ_DATA $out/share/sona-quiz
      --set-default SSL_CERT_FILE ${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt
      --prefix PATH : ${pkgs.lib.makeBinPath [ pkgs.espeak-ng ]})
  '';
  meta = {
    description = "Accessible music quiz for blind and sighted players, with songs from the 1960s to now";
    license = pkgs.lib.licenses.gpl3Plus;
    mainProgram = "sona-quiz";
  };
}
