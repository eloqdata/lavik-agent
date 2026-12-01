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

var pool = flag.String("pool", "uniform", "uniform, clustered or dispersed")
var near = flag.Bool("near", false, "change score by one without changing initial rank")

type point struct {
	op       string
	rtt, lag int64
}

var shape = flag.String("shape", "ten", "one, ten, small")

func main() {
	flag.Parse()
	boardCount, card := 1, n
	switch *shape {
	case "one":
	case "ten":
		boardCount = 10
	case "small":
		boardCount, card = 1000, 5000
	default:
		panic("invalid shape")
	}
	names := make([]string, boardCount)
	for b := range names {
		if *shape == "small" {
			names[b] = fmt.Sprintf("board:small:%04d", b)
		} else {
			names[b] = fmt.Sprintf("board:scale:%d", b+1)
		}
	}
	c := connect()
	defer c.Close()
	validate := func() {
		if c.cmd("DBSIZE") != strconv.Itoa(boardCount) {
			panic("key count mismatch")
		}
		for _, key := range names {
			if c.cmd("ZCARD "+key) != strconv.Itoa(card) {
				panic("cardinality mismatch")
			}
		}
	}
	validate()
	var byWorker = make([][]int, *clients)
	if *pool != "uniform" {
		for k := 0; k < 64; k++ {
			r := n/4 + k
			if *pool == "dispersed" {
				r = (r + 16*((k*7919)%(n/16))) % n
			}
			id := int((int64(r-9173+n) * 3835927) % n)
			if rank(id) != r {
				panic("rank inversion failed")
			}
			w := id % *clients
			byWorker[w] = append(byWorker[w], id)
		}
	}
	ops := []string{"score", "rank", "revrank", "top", "deep", "update"}
	var wg sync.WaitGroup
	samples := make([][]int64, *clients)
	detail := make([][]point, *clients)
	changed := make([]map[int]bool, *clients)
	start := time.Now()
	for w := 0; w < *clients; w++ {
		wg.Add(1)
		go func(w int) {
			defer wg.Done()
			conn := connect()
			defer conn.Close()
			boardRNG := rand.New(rand.NewSource(int64(7300 + w)))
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
				if *pool != "uniform" {
					id = byWorker[w][rng.Intn(len(byWorker[w]))]
				}
				board := 0
				if *shape == "ten" {
					board = boardRNG.Intn(boardCount)
				} else if *shape == "small" {
					board = id % boardCount
				}
				key := names[board]
				item := board*n + id
				op := *mode
				if op == "mixed" || op == "readonly" {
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
						if *mode == "readonly" {
							op = ops[0]
						}
					}
				}
				var cmd string
				switch op {
				case "score", "rank", "revrank":
					cmd = "Z" + strings.ToUpper(op) + " " + key + " " + member(id)
				case "top", "deep":
					i := 0
					if op == "deep" {
						i = card/5 + rng.Intn(card-card/5-99)
					}
					cmd = fmt.Sprintf("ZREVRANGE %s %d %d WITHSCORES", key, i, i+99)
				case "update":
					s := 2 * rank(id)
					if !flip[item] {
						s = 2*((rank(id)+n/2)%n) + 1
						if *near {
							s = 2*rank(id) + 1
						}
					}
					flip[item] = !flip[item]
					cmd = fmt.Sprintf("ZADD %s XX CH %d %s", key, s, member(id))
				default:
					panic("unknown mode")
				}
				t := time.Now()
				if *rate > 0 {
					t = scheduled
				}
				dispatch := time.Now()
				answer := conn.cmd(cmd)
				end := time.Now()
				lag := int64(0)
				if *rate > 0 {
					lag = dispatch.Sub(scheduled).Microseconds()
				}
				detail[w] = append(detail[w], point{op, end.Sub(dispatch).Microseconds(), lag})
				if op == "update" && answer != "1" {
					panic("score did not change")
				}
				samples[w] = append(samples[w], end.Sub(t).Microseconds())
			}
		}(w)
	}
	wg.Wait()
	elapsed := time.Since(start)
	batches := make([][]string, boardCount)
	flush := func(b int) {
		if len(batches[b]) > 0 {
			c.cmd("ZADD " + names[b] + " XX " + strings.Join(batches[b], " "))
			batches[b] = nil
		}
	}
	for _, states := range changed {
		for item, flipped := range states {
			if !flipped {
				continue
			}
			b, id := item/n, item%n
			batches[b] = append(batches[b], fmt.Sprintf("%d %s", 2*rank(id), member(id)))
			if len(batches[b]) == 256 {
				flush(b)
			}
		}
	}
	for b := range batches {
		flush(b)
	}
	validate()
	var us []int64
	for _, s := range samples {
		us = append(us, s...)
	}
	sort.Slice(us, func(i, j int) bool { return us[i] < us[j] })
	fmt.Fprintf(os.Stdout, "%s requests=%d qps=%.0f p50_us=%d p99_us=%d zcard=%s start_ns=%d end_ns=%d\n", *mode, len(us), float64(len(us))/elapsed.Seconds(), us[len(us)/2], us[(len(us)*99-1)/100], strconv.Itoa(card), start.UnixNano(), start.Add(elapsed).UnixNano())
	for _, op := range append(ops, "all") {
		var rtt, lag []int64
		for _, ss := range detail {
			for _, p := range ss {
				if op == "all" || p.op == op {
					rtt = append(rtt, p.rtt)
					lag = append(lag, p.lag)
				}
			}
		}
		if len(rtt) == 0 {
			continue
		}
		sort.Slice(rtt, func(i, j int) bool { return rtt[i] < rtt[j] })
		sort.Slice(lag, func(i, j int) bool { return lag[i] < lag[j] })
		i := (len(rtt)*99 - 1) / 100
		fmt.Printf("%s n=%d rtt50=%d rtt99=%d lag99=%d\n", op, len(rtt), rtt[len(rtt)/2], rtt[i], lag[i])
	}

}
