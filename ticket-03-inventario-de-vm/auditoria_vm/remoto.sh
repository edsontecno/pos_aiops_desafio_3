# Leitura somente. Nao grava arquivo no host auditado.
export LC_ALL=C
set +e

section() {
  name="$1"
  shift
  local err rc
  printf '@@AUDIT %s@@\n' "$name"
  {
    err=$(timeout -k 1s 15s "$@" 2>&1 1>&3 3>&-)
    rc=$?
  } 3>&1
  if [ "$rc" -ne 0 ] && [ -n "$err" ]; then
    printf '%s\n' "$err"
  fi
  printf '@@RC %s %s@@\n' "$name" "$rc"
}

section hostname hostname
section os cat /etc/os-release
section kernel uname -r
section units systemctl list-units --type=service --type=socket --state=active --no-legend --plain --no-pager
section swap swapon --show --noheadings
section ports ss -H -lntup

f="${HOME}/.ssh/authorized_keys"
printf '@@AUDIT keys@@\n'
if [ -e "${HOME}/.ssh" ] && [ ! -x "${HOME}/.ssh" ]; then
  printf '%s\n' "Permission denied"
  rc=1
elif [ -e "$f" ] && [ ! -r "$f" ]; then
  printf '%s\n' "Permission denied"
  rc=1
elif [ ! -e "$f" ]; then
  rc=0
else
  {
    err=$(timeout -k 1s 15s cat -- "$f" 2>&1 1>&3 3>&-)
    rc=$?
  } 3>&1
  if [ "$rc" -ne 0 ] && [ -n "$err" ]; then
    printf '%s\n' "$err"
  fi
fi
printf '@@RC keys %s@@\n' "$rc"

section rootlogin sshd -T
section ntp bash --noprofile --norc -c 'sync=$(timedatectl show -p NTPSynchronized --value) || exit $?
mech=""
if systemctl is-active --quiet chrony.service; then mech=chrony
elif systemctl is-active --quiet systemd-timesyncd.service; then mech=systemd-timesyncd
elif systemctl is-active --quiet ntp.service; then mech=ntp
elif systemctl is-active --quiet ntpd.service; then mech=ntpd
fi
printf "%s\n%s\n" "$sync" "$mech"'

exit 0
