package main

import (
	"bufio"
	"flag"
	"fmt"
	"io"
	"math/rand"
	"net"
	"strconv"
	"strings"
	"time"
)

const n = 5000000

var key string

func init() { flag.StringVar(&key, "key", "bench:board:5m", "ZSET key") }

var addr = flag.String("addr", "127.0.0.1:6379", "host:port or absolute Unix socket")
var resume = flag.Int("resume", 0, "resume this deterministic load after a verified committed prefix")
var load = flag.Bool("load", false, "create fresh dataset")
var rate = flag.Int("rate", 0, "aggregate scheduled requests per second for fixed-count mode")
var window = flag.Duration("window", 0, "optional closed-loop measurement duration")
var verify = flag.Bool("verify", false, "sample complementary ranks")
var mode = flag.String("mode", "mixed", "score,rank,revrank,top,deep,update,mixed")
var clients = flag.Int("clients", 16, "connections")
var count = flag.Int("requests", 100000, "total requests")

type client struct {
	net.Conn
	r *bufio.Reader
}

func check(e error) {
	if e != nil {
		panic(e)
	}
}
func connect() *client {
	network := "tcp"
	if strings.HasPrefix(*addr, "/") {
		network = "unix"
	}
	c, e := net.DialTimeout(network, *addr, 5*time.Second)
	check(e)
	return &client{c, bufio.NewReaderSize(c, 65536)}
}
func (c *client) reply() string {
	line, e := c.r.ReadString('\n')
	check(e)
	v := strings.TrimSuffix(line[1:], "\r\n")
	switch line[0] {
	case '-':
		panic(v)
	case ':', '+':
		return v
	case '$':
		size, e := strconv.Atoi(v)
		check(e)
		if size < 0 {
			panic("missing member")
		}
		b := make([]byte, size+2)
		_, e = io.ReadFull(c.r, b)
		check(e)
		return string(b[:size])
	case '*':
		size, e := strconv.Atoi(v)
		check(e)
		if size != 200 {
			panic("expected 100 members with scores")
		}
		for i := 0; i < size; i++ {
			c.reply()
		}
		return v
	}
	panic(line)
}
func (c *client) cmd(s string) string {
	args := strings.Fields(s)
	var frame strings.Builder
	fmt.Fprintf(&frame, "*%d\r\n", len(args))
	for _, arg := range args {
		fmt.Fprintf(&frame, "$%d\r\n%s\r\n", len(arg), arg)
	}
	_, e := io.WriteString(c, frame.String())
	check(e)
	return c.reply()
}
func member(id int) string { return fmt.Sprintf("u%015d", id) }
func rank(id int) int      { return int((int64(id)*15485863 + 9173) % n) }
func main() {
	flag.Parse()
	c := connect()
	defer c.Close()
	if c.cmd("DBSIZE") != "0" {
		panic("expected fresh empty instance")
	}
	groups := make([][]int, 1000)
	for _, id := range rand.New(rand.NewSource(42)).Perm(n) {
		g := id % len(groups)
		groups[g] = append(groups[g], id)
	}
	for g, ids := range groups {
		board := fmt.Sprintf("board:small:%04d", g)
		for i := 0; i < len(ids); i += 1024 {
			end := min(i+1024, len(ids))
			var b strings.Builder
			b.WriteString("ZADD " + board)
			for _, id := range ids[i:end] {
				fmt.Fprintf(&b, " %d %s", 2*rank(id), member(id))
			}
			if c.cmd(b.String()) != strconv.Itoa(end-i) {
				panic("load count mismatch")
			}
		}
	}
	if c.cmd("DBSIZE") != "1000" {
		c.cmd("DBSIZE SCAN")
		for i := 0; i < 30 && c.cmd("DBSIZE") != "1000"; i++ {
			time.Sleep(time.Second)
		}
	}
	if c.cmd("DBSIZE") != "1000" {
		panic("invalid key count")
	}
	for g := range groups {
		board := fmt.Sprintf("board:small:%04d", g)
		if c.cmd("ZCARD "+board) != "5000" {
			panic("invalid cardinality")
		}
		id := g + 1000*2345
		if c.cmd("ZSCORE "+board+" "+member(id)) != strconv.Itoa(2*rank(id)) {
			panic("invalid score")
		}
	}
	fmt.Println("1000 keys checked, 5000 members per key, 5000000 total")
}
