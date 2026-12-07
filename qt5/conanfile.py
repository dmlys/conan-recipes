from __future__ import annotations

import os, platform

from enum import Enum
from conan import ConanFile
from conan.errors import ConanInvalidConfiguration

from conan.tools.scm import Version
from conan.tools.files import get, copy, unzip, download
from conan.tools.layout import basic_layout
from conan.tools.build import check_max_cppstd, check_min_cppstd
from conan.tools.build import build_jobs, can_run

from conan.tools.gnu import AutotoolsToolchain, AutotoolsDeps, Autotools
from conan.tools.microsoft import VCVars


class QtRecipe(ConanFile):
	name = "qt5"
	#version = "5.15.19"

	description = "QT 5 libraries"
	license = "GPL/LGPL licence"
	homepage = "https://www.qt.io/"
	
	languages = "C++"
	package_type = "library"
	settings = "os", "compiler", "arch", "build_type"

	options = {"shared": [True, False], "fPIC": [True, False]}
	default_options = {"shared": True, "fPIC": True}
	
	no_copy_source = True
	
	exports = "qtunpack_exclude.txt"
	
	def set_version(self):
		self.version = self.version or "5.15.19"
		
	def config_options(self):
		if self.settings.compiler == "msvc":
			del self.options.fPIC

	def configure(self):
		if self.options.shared:
			self.options.rm_safe("fPIC")

	def requirements(self):
		if self.settings.os == "Windows":
			self.tool_requires("jom/[>=1]")
			self.tool_requires("strawberry-perl/[>=5]")
		else:
			self.tool_requires("system-perl/[>=5]")
		
	def source(self):
		exclude_file = os.path.join(self.recipe_folder, "qtunpack_exclude.txt")
		excludes = []
		with open(exclude_file, "r", encoding="utf-8") as f:
			# Читаем строки, убираем пробелы/переносы и игнорируем пустые строки/комментарии
			for line in f:
				line = line.strip()
				if line and not line.startswith('#'):
					excludes += [f"{line}/*"]
		
		qtv = Version(self.version)
		
		# This is bad practice. source method should not depend on settings/options.
		url = f"https://download.qt.io/archive/qt/{qtv.major}.{qtv.minor}/{self.version}/single/qt-everywhere-opensource-src-{self.version}"
		if platform.system() == "Windows":
			url += ".zip"
		else:
			url += ".tar.xz"
				
		#download(self, url=url)
		#fname = os.path.basename(url)
		#unzip(self, fname, excludes=excludes, strip_root=True)
		get(self, url, excludes=excludes, strip_root=True)
		
	def validate(self):
		check_min_cppstd(self, "11")
		
		version = Version(self.version)
		if version <= "5.15":
			raise ConanInvalidConfiguration("Only [>=5.15] version is supported")
		
	def layout(self):
		basic_layout(self, src_folder="src")
		
		# editable package mode
		local_install = "local-install"
		self.cpp.build.includedirs = [os.path.join(local_install, "include")]
		self.cpp.build.libdirs = [os.path.join(local_install, "lib")]
		self.cpp.build.bindirs = [os.path.join(local_install, "bin")]
		
		bindir = os.path.join(local_install, "bin")
		self.layouts.build.buildenv_info.prepend_path("PATH", bindir)
		self.layouts.build.runenv_info.prepend_path("PATH", bindir)
		
	def generate(self):
		if self.settings.compiler == "msvc":
			msvc_env = VCVars(self)
			msvc_env.generate()
		
		atc = AutotoolsToolchain(self)
		atc.generate()
		
	def _prepare_configure_command(self):
	
		prefix = os.path.join(self.build_folder, "local-install")
		call = os.path.join(self.source_folder, "configure")
		cmd = "\"{}\" -prefix \"{}\"".format(call, prefix)
		
		match self.settings.build_type:
			case "Release":  cmd += " -release -force-debug-info"
			case "Debug":	 cmd += " -debug"
			case _:
				if str(self.settings.build_type).find("Rel") >= 0:
					cmd += " -release -force-debug-info"
				else:
					cmd += " -debug"
		
		cmd += ' -shared' if self.options.shared == True else ' -static'
		if self.settings.compiler.get_safe('runtime') == 'static':
			cmd += ' -static-runtime'
		
		# This feature is important, without it Qt would have prefix hard-coded in QtCore.
		# It's enabled by default. relocatable was added in 5.14, so it's a new one.
		cmd += " -feature-relocatable" 
		
		cmd += " -opensource -confirm-license"
		cmd += " -opengl desktop -no-icu -no-angle "		
		cmd += " -no-plugin-manifests -mp -nomake tests -nomake examples"
		
		# make build minimal, remove skips as requirements appear
		cmd += " -gui -widgets -no-dbus -make libs -make tools"
		
		cmd += " -no-feature-sql"
		#cmd += " -no-feature-network "  # network is required by qbs
		cmd += " -skip qtactiveqt"
		#cmd += " -skip qtdeclarative" # required by qbs
		cmd += " -skip qtx11extras -skip qtlocation -skip qtlottie"
		cmd += " -skip qtquick3d -skip qtquickcontrols -skip qtquickcontrols2"
		cmd += " -skip qtquicktimeline -skip qtremoteobjects -skip qtwebglplugin"
		
		return cmd
	
	def build(self):
		jobs = build_jobs(self)
		make = "jom" if self.settings.compiler == "msvc" else "make"
		
		self.run(self._prepare_configure_command(), env="conanbuild")
		self.run(f"{make} -j{jobs}", env="conanbuild")
		self.run(f"{make} install")
			
		
	def package(self):
		copy(self, "*", src=f"{self.build_folder}/local-install", dst=self.package_folder)
		
	def package_info(self):
		# linking will be done by consumer explicitly
		self.cpp_info.libs = []
		
		# add moc, rc, qmake to PATH
		self.buildenv_info.prepend_path("PATH", "bin")
		self.runenv_info.prepend_path("PATH", "bin")
