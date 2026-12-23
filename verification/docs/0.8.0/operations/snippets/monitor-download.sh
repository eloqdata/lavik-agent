# Use a new directory on the Linux host that will run monitoring.
mkdir lavik-monitoring-stable
cd lavik-monitoring-stable
curl -fL https://github.com/eloqdata/lavik/archive/3a94af755a4f91a11e1647e2b0583eb51332dff1.tar.gz -o source.tar.gz
(
# These upstream configuration files contain no credentials.
# Containers run as other users and need readable files/traversable directories.
umask 022
tar --no-same-permissions -xzf source.tar.gz --strip-components=3 \
  lavik-3a94af755a4f91a11e1647e2b0583eb51332dff1/deploy/monitoring
)
