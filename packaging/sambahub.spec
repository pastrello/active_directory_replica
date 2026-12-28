Name: sambahub-ad-dc
Version: 4.25.4
Release: 1%{?dist}
Summary: Experimental Samba AD DC candidate for isolated testing
License: GPL-3.0-or-later
URL: https://www.samba.org/
Source0: https://download.samba.org/pub/samba/stable/samba-%{version}.tar.gz
ExclusiveArch: x86_64
BuildRequires: gcc make python3-devel python3-setuptools perl-interpreter perl-Parse-Yapp
BuildRequires: gnutls-devel libacl-devel libattr-devel libcap-devel jansson-devel
BuildRequires: libarchive-devel libtasn1-devel libtirpc-devel libuuid-devel libxcrypt-devel
BuildRequires: lmdb-devel openldap-devel pam-devel popt-devel readline-devel zlib-devel
BuildRequires: systemd-devel bison flex pkgconf-pkg-config python3-dns python3-markdown
BuildRequires: rpcsvc-proto-devel libicu-devel libblkid-devel keyutils-libs-devel
%global _build_id_links none

%description
Lab build only. No service activation or domain provisioning.

%prep
%setup -q -n samba-%{version}

%build
./configure --prefix=/opt/sambahub --sysconfdir=/etc/samba-ad \
  --localstatedir=/var/lib/samba-ad \
  --without-pam
make %{?_smp_mflags}

%install
make install DESTDIR=%{buildroot}
mkdir -p %{buildroot}/etc/samba-ad %{buildroot}/var/lib/samba-ad
find %{buildroot} -type f -name '*.pyc' -delete

%check
bin/samba -V | grep -F '%{version}'
test -x %{buildroot}/opt/sambahub/sbin/samba
test -x %{buildroot}/opt/sambahub/bin/samba-tool

%files
%license COPYING
/opt/sambahub
%dir /etc/samba-ad
%dir /var/lib/samba-ad
