from __future__ import annotations

import os, platform

from enum import Enum
from conan import ConanFile
from conan.errors import ConanInvalidConfiguration

from conan.tools.scm import Git, Version
from conan.tools.files import get, copy, unzip, download
from conan.tools.layout import basic_layout
from conan.tools.build import check_max_cppstd, check_min_cppstd
from conan.tools.build import build_jobs, can_run

from conan.tools.cmake import cmake_layout, CMakeConfigDeps, CMakeToolchain, CMake
#from conan.tools.gnu import AutotoolsToolchain, AutotoolsDeps, Autotools
#from conan.tools.microsoft import VCVars


class QbsRecipe(ConanFile):
	name = "qbs"
	#version = "3.4.0"

	description = "QBS build system"
	license = "LGPL 2.1"
	homepage = "https://github.com/qbs/qbs"
	
	package_type = "application"
	languages = "C++"
	settings = "os", "compiler", "arch", "build_type"
	
	no_copy_source = True
	
	def set_version(self):
		self.version = self.version or "3.4.0"
		
	def requirements(self):
		self.requires("qt5/[>=5.15]")
		
		if self.settings.os == "Windows":
			self.tool_requires("jom/[>=1]")
		
	def source(self):
		## # This is bad practice. source method should not depend on settings/options.
		## url = f"https://download.qt.io/official_releases/qbs/{self.version}/qbs-src-{self.version}"
		## if platform.system() == "Windows":
		## 	url += ".zip"
		## else:
		## 	url += ".tar.gz"
		## 		
		## #download(self, url=url)
		## #fname = os.path.basename(url)
		## #unzip(self, fname, excludes=excludes, strip_root=True)
		## get(self, url, excludes=excludes, strip_root=True)
		
		git = Git(self)
		git.clone(url="https://github.com/qbs/qbs", target=".")
		git.checkout(f"v{self.version}")
		git.run("submodule update --init")
		
	def validate(self):
		check_min_cppstd(self, "11")
		
	def layout(self):
		cmake_layout(self, src_folder="src")
		
		self.cpp.build.bindirs = ["bin"]
		#self.layouts.build.buildenv_info.prepend_path("PATH", "bin")
		#self.layouts.build.runenv_info.prepend_path("PATH", "bin")
		
	def generate(self):
		cd = CMakeConfigDeps(self)
		cd.generate()
		
		generator = None
		if self.settings.os == "Windows":
			# qbs project file have some problems with multi-configuration cmake generators,
			# use "NMake Makefiles" it works.
			generator = "NMake Makefiles JOM"
			
		ct = CMakeToolchain(self, generator)
		ct.cache_variables["WITH_TESTS"] = False
		ct.generate()
		
	def build(self):
		cmake = CMake(self)
		cmake.configure()
		cmake.build()
		
	def package(self):
		cmake = CMake(self)
		cmake.install()
		
	def package_info(self):
		pass
		