.PHONY: build verify clean
build:
	./scripts/build.sh
verify:
	./scripts/verify.sh
clean:
	rm -f dist/*.fpk app/bin/quicproxy
