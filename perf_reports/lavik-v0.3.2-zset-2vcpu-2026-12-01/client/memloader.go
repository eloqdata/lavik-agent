package main

import (
	"bufio"
	"flag"
	"fmt"
	"io"
	"math/rand"
	"net"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

const n = 5000000
var key string
func init(){flag.StringVar(&key,"key","bench:board:5m","ZSET key")}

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
	if *load {
		if *resume == 0 && c.cmd("EXISTS "+key) != "0" {
			panic("dataset exists")
		}
		perm := rand.New(rand.NewSource(42)).Perm(n)
		if *resume > 0 {
			if *resume > n || *resume%256 != 0 || c.cmd("ZCARD "+key) != strconv.Itoa(*resume) || c.cmd("ZSCORE "+key+" "+member(perm[*resume-1])) != strconv.Itoa(2*rank(perm[*resume-1])) {
				panic("resume boundary mismatch")
			}
		}
		for i := *resume; i < n; i += 1024 {
			var b strings.Builder
			b.WriteString("ZADD " + key)
			end := min(i+1024,n)
			for _, id := range perm[i:end] {
				fmt.Fprintf(&b, " %d %s", 2*rank(id), member(id))
			}
			if c.cmd(b.String()) != strconv.Itoa(end-i) {
				panic("load mismatch")
			}
		}
	}
	if c.cmd("ZCARD "+key) != "5000000" {
		panic("wrong cardinality")
	}
	for id := 0; (*load || *verify) && id < n; id += 500021 {
		a, e := strconv.Atoi(c.cmd("ZRANK " + key + " " + member(id)))
		check(e)
		b, e := strconv.Atoi(c.cmd("ZREVRANK " + key + " " + member(id)))
		check(e)
		if a+b != n-1 {
			panic("rank mismatch")
		}
	}
	ops := []string{"score", "rank", "revrank", "top", "deep", "update"}
	var wg sync.WaitGroup
	samples := make([][]int64, *clients)
	changed := make([]map[int]bool, *clients)
	start := time.Now()
	for w := 0; w < *clients; w++ {
		wg.Add(1)
		go func(w int) {
			defer wg.Done()
			conn := connect()
			defer conn.Close()
			rng := rand.New(rand.NewSource(int64(4200 + w)))
			flip := map[int]bool{}
			changed[w] = flip
			for j := w; (*window == 0 && j < *count) || (*window > 0 && time.Since(start) < *window); j += *clients {
				scheduled := time.Now()
				if *rate > 0 {
					scheduled = start.Add(time.Second * time.Duration(j) / time.Duration(*rate))
					time.Sleep(time.Until(scheduled))
				}
				id := w + *clients*rng.Intn((n-1-w) / *clients + 1)
				op := *mode
				if op == "mixed" {
					x := rng.Intn(10)
					switch {
					case x < 5:
						op = ops[0]
					case x == 5:
						op = ops[1]
					case x == 6:
						op = ops[2]
					case x == 7:
						op = ops[3]
					default:
						op = ops[5]
					}
				}
				var cmd string
				switch op {
				case "score", "rank", "revrank":
					cmd = "Z" + strings.ToUpper(op) + " " + key + " " + member(id)
				case "top", "deep":
					i := 0
					if op == "deep" {
						i = 1000000 + rng.Intn(n-1000000-99)
					}
					cmd = fmt.Sprintf("ZREVRANGE %s %d %d WITHSCORES", key, i, i+99)
				case "update":
					s := 2 * rank(id)
					if !flip[id] {
						s = 2*((rank(id)+n/2)%n) + 1
					}
					flip[id] = !flip[id]
					cmd = fmt.Sprintf("ZADD %s XX CH %d %s", key, s, member(id))
				default:
					panic("unknown mode")
				}
				t := time.Now()
				if *rate > 0 {
					t = scheduled
				}
				answer := conn.cmd(cmd)
				if op == "update" && answer != "1" {
					panic("score did not change")
				}
				samples[w] = append(samples[w], time.Since(t).Microseconds())
			}
		}(w)
	}
	wg.Wait()
	elapsed := time.Since(start)
	for _, states := range changed {
		var batch []string
		for id, flipped := range states {
			if flipped {
				batch = append(batch, fmt.Sprintf("%d %s", 2*rank(id), member(id)))
			}
			if len(batch) == 256 {
				c.cmd("ZADD " + key + " XX " + strings.Join(batch, " "))
				batch = nil
			}
		}
		if len(batch) > 0 {
			c.cmd("ZADD " + key + " XX " + strings.Join(batch, " "))
		}
	}
	var us []int64
	for _, s := range samples {
		us = append(us, s...)
	}
	sort.Slice(us, func(i, j int) bool { return us[i] < us[j] })
	fmt.Fprintf(os.Stdout, "%s requests=%d qps=%.0f p50_us=%d p99_us=%d zcard=%s\n", *mode, len(us), float64(len(us))/elapsed.Seconds(), us[len(us)/2], us[(len(us)*99-1)/100], c.cmd("ZCARD "+key))
}
